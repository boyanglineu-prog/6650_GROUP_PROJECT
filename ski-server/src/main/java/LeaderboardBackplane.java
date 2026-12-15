import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import javax.servlet.ServletContextEvent;
import javax.servlet.ServletContextListener;
import javax.servlet.annotation.WebListener;
import java.nio.charset.StandardCharsets;

/**
 * The bridge between the consumer application and this server's WebSocket subscribers.
 *
 * The consumer publishes every new leaderboard to a fanout exchange. Each server declares its OWN queue
 * (private, deleted when the server goes away) bound to that exchange, so every server receives every update
 * and pushes it to the subscribers it holds locally. The consumer never needs to know where a subscriber is.
 *
 * Tomcat starts this automatically when the application is deployed.
 */
@WebListener
public class LeaderboardBackplane implements ServletContextListener {
    // the consumer declares the exchange with exactly the same settings
    private static final String EXCHANGE_NAME = "skitrak.leaderboard";
    private static final long RETRY_MS = 5_000;


    private volatile Connection connection;
    private volatile boolean stopped;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        // a separate thread, so a broker that is down never delays or blocks the deployment
        Thread connector = new Thread(this::connectWithRetry, "leaderboard-backplane");
        connector.setDaemon(true);
        connector.start();
    }

    private void connectWithRetry() {
        while (!stopped) {
            try {
                connect();
                return;
            } catch (Exception e) {
                try {
                    Thread.sleep(RETRY_MS);
                } catch (InterruptedException ie) {
                    Thread.currentThread().interrupt();
                    return;
                }
            }
        }
    }

    private void connect() throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "localhost"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASSWORD", "guest"));
        factory.setConnectionTimeout(5_000);
        // if the broker restarts, the library reconnects and re-creates the queue, binding and consumer
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(2_000);

        Connection conn = factory.newConnection("ski-servlet-leaderboard");
        try {
            Channel channel = conn.createChannel();
            channel.exchangeDeclare(EXCHANGE_NAME, BuiltinExchangeType.FANOUT, false);

            // no name given: the broker creates a private, exclusive, auto-delete queue for this server
            String queue = channel.queueDeclare().getQueue();
            channel.queueBind(queue, EXCHANGE_NAME, "");

            // auto-ack: a missed leaderboard is replaced by the next one, so there is nothing to retry
            channel.basicConsume(queue, true,
                    (consumerTag, delivery) -> onLeaderboard(new String(delivery.getBody(), StandardCharsets.UTF_8)),
                    consumerTag -> { });
        } catch (Exception e) {
            // setup failed after the connection was opened: close it, otherwise every retry leaks one connection
            try {
                conn.close();
            } catch (Exception ignored) {
                // already broken
            }
            throw e;
        }

        // the store and the check of "stopped" are one step, under the same lock as contextDestroyed(): otherwise the application
        // could be destroyed while connect() was still running, find no connection to close, and leave this one open for good
        synchronized (this) {
            if (!stopped) {
                connection = conn;
                return;
            }
        }
        try {
            conn.close(); // the application was destroyed while we were connecting
        } catch (Exception ignored) {
            // already closing
        }
    }

    // runs on the AMQP library's thread; messages arrive one at a time, in order
    private void onLeaderboard(String json) {
        try {
            JsonObject board = JsonParser.parseString(json).getAsJsonObject();
            String resortID = board.get("resortID").getAsString();
            if (board.has("dayID")) {
                LeaderboardEndpoint.remember(resortID, board.get("dayID").getAsString(), json); // for subscribers that connect later
            }
            LeaderboardEndpoint.broadcast(resortID, json);
        } catch (RuntimeException e) {
            // a malformed message is skipped; the next leaderboard replaces it
        }
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        Connection conn;
        synchronized (this) {
            stopped = true;
            conn = connection;
        }
        try {
            if (conn != null) {
                conn.close();
            }
        } catch (Exception ignored) {
            // shutting down anyway
        }
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null ? fallback : value;
    }
}
