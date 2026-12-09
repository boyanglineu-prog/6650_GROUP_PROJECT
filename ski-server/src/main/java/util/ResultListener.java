package util;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Receives the "job done" messages that the agent sends to THIS server (CONCIERGE_NOTIFY=on).
 *
 * The agent writes the answer row first, then publishes the answer to the direct exchange "concierge.results" with this
 * server's id as the routing key. Only the server whose id is in the job message gets it, so there is no broadcast.
 * The queue is exclusive and deletes itself when this server's connection closes (a restarted server has lost its waiting
 * requests anyway), and messages older than 30 s are dropped. A lost message costs nothing: the row is the truth, and the
 * JobWaiter's slower poll finds it.
 *
 * The thread connects, declares, consumes, and reconnects after 2 s if the connection drops.
 */
public class ResultListener {
    public static final String EXCHANGE = "concierge.results";

    public interface Handler {
        void onResult(String jobId, int httpStatus, String json);
    }

    private final ConnectionFactory factory = new ConnectionFactory();
    private final String serverId;
    private final Handler handler;
    private volatile boolean running = true;
    private volatile Connection connection;
    private final Thread thread;
    private final AtomicLong received = new AtomicLong();
    private final AtomicLong reconnects = new AtomicLong();

    public ResultListener(String host, int port, String user, String password, String serverId, Handler handler) {
        factory.setHost(host);
        factory.setPort(port);
        factory.setUsername(user);
        factory.setPassword(password);
        factory.setConnectionTimeout(5_000);
        factory.setAutomaticRecoveryEnabled(false); // the loop below reconnects and declares everything again
        this.serverId = serverId;
        this.handler = handler;
        this.thread = new Thread(this::run, "concierge-results");
        this.thread.setDaemon(true);
    }

    public void start() {
        thread.start();
    }

    public long getReceived() {
        return received.get();
    }

    public long getReconnects() {
        return reconnects.get();
    }

    public String getServerId() {
        return serverId;
    }

    public void close() {
        running = false;
        thread.interrupt();
        Connection c = connection;
        if (c != null) {
            try {
                c.close();
            } catch (Exception ignored) {
                // closing anyway
            }
        }
    }

    private void run() {
        while (running) {
            CountDownLatch closed = new CountDownLatch(1);
            try (Connection conn = factory.newConnection("concierge-results-" + serverId)) {
                connection = conn;
                conn.addShutdownListener(cause -> closed.countDown());
                Channel ch = conn.createChannel();
                ch.exchangeDeclare(EXCHANGE, "direct", false);
                String queue = EXCHANGE + "." + serverId;
                Map<String, Object> args = new HashMap<>();
                args.put("x-message-ttl", 30_000);
                ch.queueDeclare(queue, false, true, true, args); // not durable, exclusive, auto-delete
                ch.queueBind(queue, EXCHANGE, serverId);
                DeliverCallback onMessage = (tag, delivery) -> {
                    String json = new String(delivery.getBody(), StandardCharsets.UTF_8);
                    try {
                        JsonObject obj = JsonParser.parseString(json).getAsJsonObject();
                        String jobId = obj.get("jobId").getAsString();
                        int httpStatus = "done".equals(obj.get("status").getAsString()) ? 200 : 502;
                        received.incrementAndGet();
                        handler.onResult(jobId, httpStatus, json);
                    } catch (RuntimeException e) {
                        // an unreadable message is dropped: the row and the poll still have the answer
                    }
                };
                ch.basicConsume(queue, true, onMessage, tag -> closed.countDown()); // auto-ack: the message is only a hint
                closed.await();
            } catch (InterruptedException e) {
                return;
            } catch (Exception e) {
                // the broker is down or refused: try again below
            }
            if (!running) {
                return;
            }
            reconnects.incrementAndGet();
            try {
                Thread.sleep(2_000);
            } catch (InterruptedException e) {
                return;
            }
        }
    }
}
