package consumer;

import com.google.gson.Gson;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Consumer;

/**
 * The RabbitMQ queue "skitrak.dlq": swipes that could not be written to the database.
 * One message per swipe, durable, so nothing is lost when the broker restarts.
 * It is a separate queue declared here, so the resort.N queues and their arguments are not touched.
 */
public class DeadLetterQueue {
    public static final String QUEUE = "skitrak.dlq";

    private final ChannelPool pool;
    private final Gson gson = new Gson();
    private final AtomicLong published = new AtomicLong();
    private final AtomicLong publishFailures = new AtomicLong();
    private final AtomicLong replayed = new AtomicLong();

    public DeadLetterQueue(Config config) {
        pool = new ChannelPool(config.host, config.port, config.user, config.password, 2);
        pool.setSetup(channel -> channel.queueDeclare(QUEUE, true, false, false, null)); // runs again after a reconnect
        try {
            pool.init();
        } catch (Exception e) {
            // not fatal: the first publish reconnects on demand
        }
    }

    /** Publish all swipes. True only if every one was sent (the caller keeps them in memory otherwise). */
    public boolean publish(List<SwipeEvent> events) {
        Channel channel = null;
        try {
            channel = pool.borrowChannel();
            for (SwipeEvent event : events) {
                channel.basicPublish("", QUEUE, MessageProperties.PERSISTENT_BASIC,
                        gson.toJson(event).getBytes(StandardCharsets.UTF_8));
            }
            published.addAndGet(events.size());
            return true;
        } catch (Exception e) {
            publishFailures.incrementAndGet();
            return false;
        } finally {
            pool.returnChannel(channel);
        }
    }

    /**
     * Take up to max swipes out of the DLQ and hand each to the sink (which puts it back into the database buffer).
     * A message is acknowledged only after the sink took it. Returns how many were replayed.
     */
    public int replay(int max, Consumer<SwipeEvent> sink) {
        Channel channel = null;
        int count = 0;
        try {
            channel = pool.borrowChannel();
            while (count < max) {
                GetResponse response = channel.basicGet(QUEUE, false);
                if (response == null) {
                    break; // empty
                }
                SwipeEvent event = gson.fromJson(new String(response.getBody(), StandardCharsets.UTF_8), SwipeEvent.class);
                if (event != null && event.isValid()) {
                    sink.accept(event);
                }
                channel.basicAck(response.getEnvelope().getDeliveryTag(), false);
                count++;
            }
        } catch (Exception e) {
            publishFailures.incrementAndGet();
        } finally {
            pool.returnChannel(channel);
        }
        replayed.addAndGet(count);
        return count;
    }

    /** Messages waiting in the DLQ right now, or -1 if the broker cannot be asked. */
    public long depth() {
        Channel channel = null;
        try {
            channel = pool.borrowChannel();
            AMQP.Queue.DeclareOk ok = channel.queueDeclarePassive(QUEUE);
            return ok.getMessageCount();
        } catch (Exception e) {
            return -1;
        } finally {
            pool.returnChannel(channel);
        }
    }

    public long getPublished() {
        return published.get();
    }

    public long getReplayed() {
        return replayed.get();
    }

    public long getPublishFailures() {
        return publishFailures.get();
    }

    public void close() {
        pool.close();
    }
}
