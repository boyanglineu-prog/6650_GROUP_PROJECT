package consumer;

import java.util.concurrent.CountDownLatch;

/**
 * Entry point. Run with:  java -jar ski-consumer.jar
 * Settings come from environment variables (see Config).
 *
 * Queue (resort.N) -> consumer worker -> Aggregator (per-skier vertical, per-resort top-N)
 *                  -> LeaderboardBroadcaster (fanout exchange) -> WebSocket servers -> subscribers
 */
public class ConsumerApp {

    public static void main(String[] args) throws Exception {
        Config config = new Config();

        Aggregator aggregator = new Aggregator(config.topN, config.dedupeCapacity);
        DbWriters dbWriter = config.dbUrl.isEmpty() ? null : new DbWriters(config);
        aggregator.setDbWriter(dbWriter);
        LeaderboardBroadcaster broadcaster = new LeaderboardBroadcaster(config);
        ConsumerPool pool = new ConsumerPool(config, aggregator, broadcaster);

        // the health endpoint is up first, so a monitor can see "not healthy yet" while we wait for the broker
        HealthServer health = new HealthServer(pool, config.healthPort);
        health.start();

        CountDownLatch stopped = new CountDownLatch(1);
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            pool.stop();
            if (dbWriter != null) {
                dbWriter.close(); // writes what is still buffered
            }
            broadcaster.close();
            health.stop();
            stopped.countDown();
        }, "shutdown"));

        pool.start();

        stopped.await(); // keep the process alive until it is told to stop
    }
}
