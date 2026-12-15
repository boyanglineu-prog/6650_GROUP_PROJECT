package consumer;

import com.google.gson.Gson;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * GET  /health  returns 200 when the consumer is connected and all workers are running, 503 otherwise.
 *               The body always carries the counters (rates, queue depths, consumer lag).
 * POST /dbconfig?batch=N&flushMs=M  changes the database batch size / flush interval while running.
 * POST /dlq/replay?max=N  moves up to N swipes from the dead-letter queue back into the database buffers.
 * POST /reset   zeroes the counters, the lag histogram and the aggregated standings (use between test runs).
 */
public class HealthServer {
    private final HttpServer server;
    private final ExecutorService executor = Executors.newFixedThreadPool(4); // the default is ONE thread: a long replay would block /health
    private final Gson gson = new Gson();

    public HealthServer(ConsumerPool pool, int port) throws IOException {
        this.server = HttpServer.create(new InetSocketAddress(port), 0);
        server.setExecutor(executor);

        server.createContext("/health", exchange -> {
            Map<String, Object> status = pool.status();
            send(exchange, pool.isHealthy() ? 200 : 503, gson.toJson(status));
        });

        // POST /dbconfig?batch=1000&flushMs=500 changes the database write batching without a restart
        server.createContext("/dbconfig", exchange -> {
            if (!"POST".equals(exchange.getRequestMethod())) {
                send(exchange, 405, "{\"error\":\"use POST\"}");
                return;
            }
            Integer batch = null;
            Integer flushMs = null;
            String query = exchange.getRequestURI().getRawQuery();
            try {
                for (String pair : query == null ? new String[0] : query.split("&")) {
                    String[] kv = pair.split("=", 2);
                    if (kv.length == 2 && kv[0].equals("batch")) {
                        batch = Integer.parseInt(kv[1]);
                    } else if (kv.length == 2 && kv[0].equals("flushMs")) {
                        flushMs = Integer.parseInt(kv[1]);
                    }
                }
            } catch (NumberFormatException e) {
                send(exchange, 400, "{\"error\":\"batch and flushMs must be integers\"}");
                return;
            }
            send(exchange, 200, gson.toJson(pool.configureDb(batch, flushMs)));
        });

        server.createContext("/dlq/replay", exchange -> {
            if (!"POST".equals(exchange.getRequestMethod())) {
                send(exchange, 405, "{\"error\":\"use POST\"}");
                return;
            }
            int max = 1_000_000;
            String query = exchange.getRequestURI().getRawQuery();
            try {
                if (query != null && query.startsWith("max=")) {
                    max = Integer.parseInt(query.substring(4));
                }
            } catch (NumberFormatException e) {
                send(exchange, 400, "{\"error\":\"max must be an integer\"}");
                return;
            }
            send(exchange, 200, "{\"replayed\":" + pool.replayDlq(max) + "}");
        });

        server.createContext("/reset", exchange -> {
            if (!"POST".equals(exchange.getRequestMethod())) {
                send(exchange, 405, "{\"error\":\"use POST\"}");
                return;
            }
            pool.reset();
            send(exchange, 200, "{\"reset\":true}");
        });
    }

    private static void send(HttpExchange exchange, int status, String json) throws IOException {
        byte[] body = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().add("Content-Type", "application/json");
        exchange.sendResponseHeaders(status, body.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(body);
        }
    }

    public void start() {
        server.start();
    }

    public void stop() {
        server.stop(0);
        executor.shutdownNow();
    }
}
