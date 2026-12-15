package consumer;

import com.google.gson.Gson;
import com.google.gson.JsonSyntaxException;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.Delivery;
import com.rabbitmq.client.ShutdownSignalException;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

/**
 * A pool of consumer workers over the resort queues (resort.1 ... resort.N).
 *
 * - Each worker owns one Channel and a fixed subset of the queues (queue i goes to worker (i-1) % workers),
 *   so the queues are spread evenly.
 * - A queue is only ever consumed by ONE worker, so one resort's swipes are applied in order.
 *   That is also why there are never more workers than queues.
 * - A monitor watches how many messages are waiting and adds or removes workers. Scaling moves whole queues
 *   between workers (stop all, wait for in-flight messages, start with the new count).
 * - Tuning knobs (see Config): worker count, prefetch, and ack batch size.
 */
public class ConsumerPool {
    private static final String QUEUE_PREFIX = "resort.";
    private static final long REBALANCE_COOLDOWN_MS = 15_000;
    private static final int LOW_DEPTH_CHECKS_BEFORE_SCALE_DOWN = 3;
    private static final long DRAIN_TIMEOUT_MS = 10_000;

    private final Config config;
    private final Aggregator aggregator;
    private final LeaderboardBroadcaster broadcaster;
    private final Gson gson = new Gson();

    private final ConnectionFactory factory = new ConnectionFactory();
    private final ExecutorService callbackExecutor; // the threads the AMQP library runs our handlers on
    private final ScheduledExecutorService monitor = Executors.newSingleThreadScheduledExecutor(r -> {
        Thread t = new Thread(r, "scaling-monitor");
        t.setDaemon(true);
        return t;
    });
    private final ScheduledExecutorService ackFlusher = Executors.newSingleThreadScheduledExecutor(r -> {
        Thread t = new Thread(r, "ack-flusher");
        t.setDaemon(true);
        return t;
    });

    // pool 2: applies swipes to the in-memory standings and buffers them for the database. One single-thread executor
    // per shard, and a resort always maps to the same shard, so one resort's swipes stay in order.
    private final ThreadPoolExecutor[] aggregators;

    private volatile Connection connection;
    private final List<Worker> workers = new ArrayList<>();
    // read by /health without taking the pool lock: a rebalance holds that lock for up to DRAIN_TIMEOUT_MS
    private volatile List<Worker> workerView = java.util.Collections.emptyList();
    private final Object depthLock = new Object(); // guards depthSum and depthSamples
    private Channel monitorChannel;

    private volatile int targetWorkers;
    private volatile boolean stopped;
    private long lastRebalanceMs;
    private int lowDepthStreak;

    // queue depth and rate, sampled by the monitor every monitorIntervalSec
    private volatile long lastQueueDepth;
    private volatile long[] queueDepths = new long[0];
    private volatile long peakQueueDepth;
    private double depthSum;
    private long depthSamples;
    private volatile double processedPerSec;
    private long lastProcessedSample;
    private long lastSampleMs;
    private final AtomicLong monitorFailures = new AtomicLong();
    private volatile String lastMonitorError = "";

    private final LagStats lag = new LagStats();

    private final AtomicInteger inFlight = new AtomicInteger(); // handlers running right now
    private final AtomicLong retries = new AtomicLong();
    private final AtomicLong failedMessages = new AtomicLong();
    private final AtomicLong malformedMessages = new AtomicLong();

    public ConsumerPool(Config config, Aggregator aggregator, LeaderboardBroadcaster broadcaster) {
        this.config = config;
        this.aggregator = aggregator;
        this.broadcaster = broadcaster;

        // a few spare threads on top of one per worker, so a recovery never waits for a thread
        this.callbackExecutor = Executors.newFixedThreadPool(config.maxThreads + 2, r -> {
            Thread t = new Thread(r, "consumer-callback");
            t.setDaemon(true);
            return t;
        });

        aggregators = new ThreadPoolExecutor[config.aggregatorThreads];
        for (int i = 0; i < aggregators.length; i++) {
            final int shard = i;
            aggregators[i] = new ThreadPoolExecutor(1, 1, 0L, TimeUnit.MILLISECONDS, new LinkedBlockingQueue<>(), r -> {
                Thread t = new Thread(r, "aggregator-" + shard);
                t.setDaemon(true);
                return t;
            }); // queue length is bounded by the consumers' prefetch (unacked messages), so it cannot grow without limit
        }

        factory.setHost(config.host);
        factory.setPort(config.port);
        factory.setUsername(config.user);
        factory.setPassword(config.password);
        factory.setConnectionTimeout(5_000);
        factory.setSharedExecutor(callbackExecutor);
        // if the connection drops the library reconnects and re-registers the consumers by itself
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(2_000);
    }

    // ---------------------------------------------------------------- lifecycle

    public void start() throws InterruptedException {
        connectWithRetry();
        awaitQueues();
        synchronized (this) {
            startWorkers(config.minThreads);
        }
        monitor.scheduleWithFixedDelay(this::monitorTick,
                config.monitorIntervalSec, config.monitorIntervalSec, TimeUnit.SECONDS);
        if (config.ackBatchSize > 1) {
            ackFlusher.scheduleWithFixedDelay(this::flushAcks, config.ackFlushMs, config.ackFlushMs, TimeUnit.MILLISECONDS);
        }
    }

    public void stop() {
        stopped = true;
        monitor.shutdownNow();
        ackFlusher.shutdownNow();
        synchronized (this) {
            stopWorkers();
        }
        try {
            if (connection != null) {
                connection.close();
            }
        } catch (Exception ignored) {
            // shutting down anyway
        }
        for (ThreadPoolExecutor aggregator : aggregators) {
            aggregator.shutdown();
        }
        callbackExecutor.shutdown();
    }

    // the broker may not be up yet (or the consumer may be started first): keep trying
    private void connectWithRetry() throws InterruptedException {
        while (!stopped) {
            try {
                connection = factory.newConnection("ski-consumer");
                return;
            } catch (IOException | TimeoutException e) {
                Thread.sleep(2_000);
            }
        }
    }

    // the servlet declares the queues (with their TTL and limits); do not redeclare them with other arguments
    private void awaitQueues() throws InterruptedException {
        for (int i = 1; i <= config.numResorts && !stopped; i++) {
            String queue = QUEUE_PREFIX + i;
            while (!queueExists(queue) && !stopped) {
                Thread.sleep(2_000);
            }
        }
    }

    // a failed passive declare closes the channel, so use a throwaway one
    private boolean queueExists(String queue) {
        try (Channel probe = connection.createChannel()) {
            probe.queueDeclarePassive(queue);
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    /** Change the database batch size / flush interval while running (null = keep). Returns the writer's counters. */
    public Map<String, Object> configureDb(Integer batchSize, Integer flushMs) {
        return aggregator.configureDb(batchSize, flushMs);
    }

    /** Move up to max swipes from skitrak.dlq back into the database buffers. */
    public int replayDlq(int max) {
        return aggregator.replayDlq(max);
    }

    /** Zero all counters, the lag histogram and the aggregated standings. Call it between test runs. */
    public synchronized void reset() {
        aggregator.reset();
        broadcaster.resetCounters();
        lag.reset();
        retries.set(0);
        failedMessages.set(0);
        malformedMessages.set(0);
        monitorFailures.set(0);
        lastMonitorError = "";
        peakQueueDepth = 0;
        synchronized (depthLock) {
            depthSum = 0;
            depthSamples = 0;
        }
        lastProcessedSample = 0;
        lastSampleMs = 0;
        processedPerSec = 0;
    }

    // ---------------------------------------------------------------- workers

    private class Worker {
        final int id;
        final List<String> queues = new ArrayList<>();
        Channel channel;
        volatile boolean consuming; // true once every queue of this worker has its consumer

        // batch acknowledgements: the newest processed delivery tag that is not acknowledged yet.
        // Tags on one channel only grow, so one multiple-ack of the newest covers all the older ones.
        private long pendingTag;
        private int pendingCount;

        Worker(int id) {
            this.id = id;
        }

        void start() throws IOException {
            Channel old = channel;
            if (old != null && old.isOpen()) { // a retry after a start that stopped half way: drop its channel first
                try {
                    old.close();
                } catch (Exception ignored) {
                    // already closing
                }
            }
            Channel ch = connection.createChannel();
            channel = ch;
            ch.basicQos(config.prefetch); // at most this many unacknowledged messages at once
            for (String queue : queues) {
                ch.basicConsume(queue, false, "worker-" + id + "-" + queue,
                        (consumerTag, delivery) -> handle(this, ch, delivery),
                        consumerTag -> { }); // the broker cancelled this consumer (for example the queue was deleted)
            }
            consuming = true;
        }

        // called from this worker's callback thread after a message was fully applied
        synchronized void ack(Channel ch, long tag) throws IOException {
            if (config.ackBatchSize <= 1 || aggregators.length > 1) { // a multiple-ack would also ack older messages another shard has not finished
                ch.basicAck(tag, false);
                return;
            }
            pendingTag = tag;
            pendingCount++;
            if (pendingCount >= config.ackBatchSize) {
                ch.basicAck(pendingTag, true);
                pendingCount = 0;
            }
        }

        // acknowledge a partly filled batch (called by the flusher, and before closing the channel)
        synchronized void flush() {
            if (pendingCount == 0 || channel == null || !channel.isOpen()) {
                return;
            }
            try {
                channel.basicAck(pendingTag, true);
                pendingCount = 0;
            } catch (IOException | ShutdownSignalException e) {
                // channel is going away: the broker redelivers and the dedupe cache protects the totals
            }
        }

        // closing the channel hands every unacknowledged message back to its queue, in its original position
        void stop() {
            flush();
            try {
                if (channel != null && channel.isOpen()) {
                    channel.close();
                }
            } catch (Exception ignored) {
                // already closing
            }
        }
    }

    private synchronized void flushAcks() {
        for (Worker worker : workers) {
            worker.flush();
        }
    }

    // call with the lock held
    private void startWorkers(int count) {
        targetWorkers = count;
        for (int w = 0; w < count; w++) {
            workers.add(new Worker(w));
        }
        for (int i = 1; i <= config.numResorts; i++) {
            workers.get((i - 1) % count).queues.add(QUEUE_PREFIX + i); // fair, round-robin split
        }
        for (Worker worker : workers) {
            try {
                worker.start();
            } catch (IOException | RuntimeException e) {
                // this worker is not running: /health reports it, and the next monitorTick() starts it again
            }
        }
        workerView = new ArrayList<>(workers);
        lastRebalanceMs = System.currentTimeMillis();
    }

    // call with the lock held
    private void stopWorkers() {
        for (Worker worker : workers) {
            worker.stop();
        }
        workers.clear();
        workerView = java.util.Collections.emptyList();
        // let handlers that were running finish, so the next owner of a queue never overlaps with the old one
        long deadline = System.currentTimeMillis() + DRAIN_TIMEOUT_MS;
        while (inFlight.get() > 0 && System.currentTimeMillis() < deadline) {
            try {
                Thread.sleep(20);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return;
            }
        }
    }

    private void rebalance(int newCount) {
        stopWorkers();
        startWorkers(newCount);
    }

    // ---------------------------------------------------------------- handling one message

    // Pool 1 (the AMQP callback thread) only parses and validates, then hands the swipe to its aggregator shard.
    // The message is acknowledged by the aggregator thread, after the swipe is applied and buffered for the database.
    private void handle(Worker worker, Channel channel, Delivery delivery) {
        inFlight.incrementAndGet();
        boolean handedOver = false;
        try {
            long tag = delivery.getEnvelope().getDeliveryTag();

            SwipeEvent event;
            try {
                event = gson.fromJson(new String(delivery.getBody(), StandardCharsets.UTF_8), SwipeEvent.class);
            } catch (JsonSyntaxException e) {
                event = null;
            }
            if (event == null || !event.isValid()) {
                // retrying cannot fix a malformed message: drop it
                malformedMessages.incrementAndGet();
                channel.basicNack(tag, false, false);
                return;
            }

            final SwipeEvent swipe = event;
            int shard = Math.floorMod(swipe.resortID.hashCode(), aggregators.length);
            try {
                aggregators[shard].execute(() -> apply(worker, channel, tag, swipe));
                handedOver = true;
            } catch (RejectedExecutionException e) {
                // shutting down: not acknowledged, so the broker redelivers it
            }
        } catch (IOException | ShutdownSignalException e) {
            // channel closed before the nack: the message will be redelivered
        } finally {
            if (!handedOver) {
                inFlight.decrementAndGet();
            }
        }
    }

    // runs on an aggregator thread
    private void apply(Worker worker, Channel channel, long tag, SwipeEvent event) {
        try {
            for (int attempt = 0; attempt < config.maxAttempts; attempt++) {
                try {
                    String leaderboardJson = aggregator.process(event); // idempotent: safe to run again
                    if (leaderboardJson != null) {
                        broadcaster.publish(leaderboardJson);
                    }
                    recordLag(event);
                    worker.ack(channel, tag); // only after the swipe is aggregated
                    return;
                } catch (ShutdownSignalException closed) {
                    return; // the channel is gone (rebalance or reconnect): the broker redelivers, dedupe protects us
                } catch (Exception e) {
                    retries.incrementAndGet();
                    if (attempt < config.maxAttempts - 1) {
                        sleepQuietly(100L << attempt);
                    }
                }
            }

            // out of attempts: give up on this message so it does not block the queue
            failedMessages.incrementAndGet();
            channel.basicNack(tag, false, false);
        } catch (IOException | ShutdownSignalException e) {
            // channel closed before the nack: the message will be redelivered
        } finally {
            inFlight.decrementAndGet();
        }
    }

    // consumer lag: from the moment the ingest server created the event until it is applied here
    private void recordLag(SwipeEvent event) {
        if (event.timestamp == null) {
            return;
        }
        try {
            lag.record(System.currentTimeMillis() - Instant.parse(event.timestamp).toEpochMilli());
        } catch (RuntimeException e) {
            // an unparsable timestamp only means no lag sample for this message
        }
    }

    private static void sleepQuietly(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    // ---------------------------------------------------------------- scaling and sampling

    private synchronized void monitorTick() {
        if (stopped) {
            return;
        }
        try {
            for (Worker worker : workers) {
                if (!worker.consuming) { // its start failed (for example a broker blip): its queues have no consumer
                    try {
                        worker.start();
                    } catch (IOException | RuntimeException e) {
                        monitorFailures.incrementAndGet();
                        lastMonitorError = "worker " + worker.id + " not started: " + e;
                    }
                }
            }
            sampleRate();
            long depth = sampleQueueDepth();

            if (System.currentTimeMillis() - lastRebalanceMs < REBALANCE_COOLDOWN_MS) {
                return; // just rebalanced, let it settle
            }
            if (depth > config.scaleUpDepth && targetWorkers < config.maxThreads) {
                lowDepthStreak = 0;
                rebalance(targetWorkers + 1);
            } else if (depth < config.scaleDownDepth && targetWorkers > config.minThreads) {
                if (++lowDepthStreak >= LOW_DEPTH_CHECKS_BEFORE_SCALE_DOWN) {
                    lowDepthStreak = 0;
                    rebalance(targetWorkers - 1);
                }
            } else {
                lowDepthStreak = 0;
            }
        } catch (Exception e) {
            // keep the reason visible in /health, since there is no log
            monitorFailures.incrementAndGet();
            lastMonitorError = e.toString();
        }
    }

    // messages applied per second since the previous sample
    private void sampleRate() {
        long now = System.currentTimeMillis();
        long processed = aggregator.getSwipesProcessed();
        if (lastSampleMs > 0 && now > lastSampleMs) {
            processedPerSec = (processed - lastProcessedSample) * 1000.0 / (now - lastSampleMs);
        }
        lastProcessedSample = processed;
        lastSampleMs = now;
    }

    // messages waiting (ready, not yet delivered) in each resort queue; returns the total
    private long sampleQueueDepth() throws IOException {
        if (monitorChannel == null || !monitorChannel.isOpen()) {
            monitorChannel = connection.createChannel();
        }
        long[] depths = new long[config.numResorts];
        long total = 0;
        try {
            for (int i = 1; i <= config.numResorts; i++) {
                depths[i - 1] = monitorChannel.queueDeclarePassive(QUEUE_PREFIX + i).getMessageCount();
                total += depths[i - 1];
            }
        } catch (IOException e) {
            monitorChannel = null; // a missing queue closes the channel, start a new one next time
            throw e;
        }
        queueDepths = depths;
        lastQueueDepth = total;
        peakQueueDepth = Math.max(peakQueueDepth, total);
        synchronized (depthLock) {
            depthSum += total;
            depthSamples++;
        }
        return total;
    }

    // ---------------------------------------------------------------- health

    public boolean isHealthy() {
        Connection conn = connection;
        if (conn == null || !conn.isOpen()) {
            return false;
        }
        List<Worker> view = workerView;
        if (view.size() != targetWorkers) {
            return false;
        }
        for (Worker worker : view) {
            Channel ch = worker.channel;
            if (!worker.consuming || ch == null || !ch.isOpen()) {
                return false;
            }
        }
        return true;
    }

    public Map<String, Object> status() {
        Map<String, Object> status = new LinkedHashMap<>();
        status.put("healthy", isHealthy());
        status.put("connected", connection != null && connection.isOpen());
        status.put("workers", targetWorkers);
        status.put("prefetch", config.prefetch);
        status.put("ackBatchSize", config.ackBatchSize);
        status.put("aggregatorThreads", aggregators.length);
        long waiting = 0;
        for (ThreadPoolExecutor aggregator : aggregators) {
            waiting += aggregator.getQueue().size();
        }
        status.put("aggregatorQueued", waiting);

        status.put("swipesProcessed", aggregator.getSwipesProcessed());
        status.put("processedPerSec", Math.round(processedPerSec));
        status.put("lag", lag.snapshot());

        status.put("queuedMessages", lastQueueDepth);
        status.put("queueDepths", queueDepths);
        status.put("peakQueueDepth", peakQueueDepth);
        long samples;
        double sum;
        synchronized (depthLock) {
            samples = depthSamples;
            sum = depthSum;
        }
        status.put("avgQueueDepth", samples == 0 ? 0 : Math.round(sum / samples));
        status.put("monitorFailures", monitorFailures.get());
        status.put("lastMonitorError", lastMonitorError);

        status.put("duplicatesSkipped", aggregator.getDuplicates());
        status.put("leaderboardChanges", aggregator.getLeaderboardChanges());
        status.put("trackedSkiers", aggregator.getTrackedSkiers());
        status.putAll(aggregator.dbStatus());
        status.put("broadcastsSent", broadcaster.getSent());
        status.put("broadcastsFailed", broadcaster.getFailed());
        status.put("retries", retries.get());
        status.put("droppedAfterRetries", failedMessages.get());
        status.put("malformedDropped", malformedMessages.get());
        return status;
    }
}
