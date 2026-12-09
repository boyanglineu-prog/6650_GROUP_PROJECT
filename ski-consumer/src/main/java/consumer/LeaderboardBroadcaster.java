package consumer;

import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ShutdownSignalException;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Publishes a new leaderboard to the fanout exchange. Every WebSocket server (Tomcat) has its own queue
 * bound to that exchange, so every server gets the update and pushes it to the subscribers it holds.
 * The consumer never needs to know which server holds which subscriber.
 */
public class LeaderboardBroadcaster {
    // the WebSocket servers declare the exchange with exactly the same settings
    public static final String EXCHANGE_NAME = "skitrak.leaderboard";
    private static final int POOL_SIZE = 8; // several consumer threads can broadcast at the same time


    private final ChannelPool pool;
    private final AtomicLong sent = new AtomicLong();
    private final AtomicLong failed = new AtomicLong();

    public LeaderboardBroadcaster(Config config) {
        pool = new ChannelPool(config.host, config.port, config.user, config.password, POOL_SIZE);
        // runs again after every reconnect
        pool.setSetup(channel -> channel.exchangeDeclare(EXCHANGE_NAME, BuiltinExchangeType.FANOUT, false));
        try {
            pool.init();
        } catch (IOException | TimeoutException | RuntimeException e) {
            // not fatal: publish() reconnects on demand
        }
    }

    /**
     * Send one leaderboard. A failed broadcast is only counted: the standings are in memory and the next
     * change sends fresh ones, so the swipe itself must not be retried because of it.
     */
    public void publish(String leaderboardJson) {
        Channel channel = null;
        try {
            channel = pool.borrowChannel();
            channel.basicPublish(EXCHANGE_NAME, "", null, leaderboardJson.getBytes(StandardCharsets.UTF_8));
            sent.incrementAndGet();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            failed.incrementAndGet();
        } catch (IOException | TimeoutException | ShutdownSignalException e) {
            failed.incrementAndGet();
        } finally {
            pool.returnChannel(channel);
        }
    }

    public void resetCounters() {
        sent.set(0);
        failed.set(0);
    }

    public long getSent() {
        return sent.get();
    }

    public long getFailed() {
        return failed.get();
    }

    public void close() {
        pool.close();
    }
}
