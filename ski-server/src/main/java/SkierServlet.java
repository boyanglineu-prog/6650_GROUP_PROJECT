import com.google.gson.Gson;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.google.gson.JsonSyntaxException;
import model.LiftRide;
import model.LiftRideEvent;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ShutdownSignalException;
import model.ResponseMsg;
import util.ChannelPool;
import util.RequestStats;
import util.RateLimiter;
import util.RedisCacheClient;
import util.StatsDao;

import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.InetAddress;
import java.sql.SQLException;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeoutException;



public class SkierServlet extends HttpServlet {

    private static final String SERVER_ID = resolveServerId();
    private final Gson gson = new Gson();

    private static final String EXCHANGE_NAME = "skitrak.exchange"; // topic exchange
    private static final String QUEUE_PREFIX = "resort."; // queues and routing keys: resort.1 ... resort.10
    private static final int NUM_RESORTS = 10;
    private static final int QUEUE_TTL_MS = 60_000;      // messages expire after 60 s
    private static final int QUEUE_MAX_LENGTH = 100_000; // at most 100,000 messages per queue
    // channels per server; a tuning knob (export CHANNEL_POOL_SIZE=... in setenv.sh)
    private static final int CHANNEL_POOL_SIZE = Integer.parseInt(envOrDefault("CHANNEL_POOL_SIZE", "200"));
    private ChannelPool channelPool;
    // rate limits for the two database read endpoints (per client address, per node); the ingest POST is not limited.
    // /metrics runs about ten queries, so it gets a much lower limit than the single-query skier stats
    private final RateLimiter statsLimiter = new RateLimiter(
            Double.parseDouble(envOrDefault("STATS_RATE_PER_SEC", "50")), Integer.parseInt(envOrDefault("STATS_RATE_BURST", "100")));
    private final RateLimiter metricsLimiter = new RateLimiter(
            Double.parseDouble(envOrDefault("METRICS_RATE_PER_SEC", "2")), Integer.parseInt(envOrDefault("METRICS_RATE_BURST", "5")));

    private StatsDao statsDao; // null when DB_URL is not set: the stats endpoints then answer 503
    private Map<Integer, Integer> liftVerticals; // liftID -> vertical (ft), loaded once in init()

    // runs once when Tomcat creates the servlet, get the connection pool ready
    @Override
    public void init() throws ServletException {
        // fail loudly if the lookup table is missing: every event needs a vertical
        try {
            liftVerticals = loadLiftVerticals();
        } catch (IOException e) {
            throw new ServletException("cannot load lift_vertical.json", e);
        }

        channelPool = new ChannelPool(
                envOrDefault("RABBITMQ_HOST", "localhost"),
                Integer.parseInt(envOrDefault("RABBITMQ_PORT", "5672")),
                envOrDefault("RABBITMQ_USER", "guest"),
                envOrDefault("RABBITMQ_PASSWORD", "guest"),
                CHANNEL_POOL_SIZE);
        // tell Rabbit what I need: runs inside init() and again after every reconnect
        channelPool.setSetup(SkierServlet::declareQueues);
        try {
            channelPool.init();
        } catch (IOException | TimeoutException e) {
            // do not stop the servlet: borrowChannel() will try to reconnect on the next request
        }

        // the database is only read here (the consumer writes it); without DB_URL the stats endpoints are off
        String dbUrl = envOrDefault("DB_URL", "");
        if (!dbUrl.isEmpty()) {
            statsDao = new StatsDao(dbUrl,
                    envOrDefault("DB_USER", "ski"),
                    envOrDefault("DB_PASSWORD", ""),
                    Integer.parseInt(envOrDefault("DB_POOL_SIZE", "5")),
                    Long.parseLong(envOrDefault("STATS_CACHE_TTL_MS", "0")),       // 0 = no cache for GET /skiers/{id}/stats
                    Integer.parseInt(envOrDefault("STATS_CACHE_MAX", "20000")),
                    RedisCacheClient.fromEnv()); // null without REDIS_HOST: the caches then stay in this server's memory
            getServletContext().setAttribute("statsDao", statsDao); // shared with ResortServlet (the agent's leaderboard tool)
        }
    }

    // don't forget to close the channel pool
    @Override
    public void destroy() {
        if (channelPool != null) { // null if init() failed before the pool was created
            channelPool.close();
        }
        if (statsDao != null) {
            statsDao.close();
        }
    }

    // reads lift_vertical.json (packaged in WEB-INF/classes) into liftID -> vertical (ft)
    private static Map<Integer, Integer> loadLiftVerticals() throws IOException {
        try (InputStream in = SkierServlet.class.getResourceAsStream("/lift_vertical.json")) {
            if (in == null) {
                throw new IOException("lift_vertical.json not found on the classpath");
            }
            JsonObject lifts = JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8))
                    .getAsJsonObject().getAsJsonObject("lifts");
            Map<Integer, Integer> table = new HashMap<>();
            for (Map.Entry<String, JsonElement> entry : lifts.entrySet()) {
                table.put(Integer.parseInt(entry.getKey()), entry.getValue().getAsInt());
            }
            return Collections.unmodifiableMap(table); // read-only, safe to share between request threads
        }
    }

    // declaring is idempotent, so it is safe to run on every (re)connect
    private static void declareQueues(Channel channel) throws IOException {
        channel.exchangeDeclare(EXCHANGE_NAME, BuiltinExchangeType.TOPIC, true); // durable

        // same limits for every queue
        Map<String, Object> args = new HashMap<>();
        args.put("x-message-ttl", QUEUE_TTL_MS);
        args.put("x-max-length", QUEUE_MAX_LENGTH);
        args.put("x-overflow", "drop-head"); // when full, the oldest message is dropped

        // one queue per resort, bound with the key "resort.N"
        for (int i = 1; i <= NUM_RESORTS; i++) {
            String name = QUEUE_PREFIX + i;
            channel.queueDeclare(name, true, false, false, args); // durable queue
            channel.queueBind(name, EXCHANGE_NAME, name);
        }
    }

    private static String envOrDefault(String name, String fallback) {
        String value = System.getenv(name);
        return value == null ? fallback : value;
    }

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse res) throws ServletException, IOException {

        String servletPath = req.getServletPath();
        String urlPath = req.getPathInfo();


        res.setContentType("application/json");
        res.setCharacterEncoding("UTF-8");

        // Special endpoint for statistics
        if ("/stats".equals(servletPath)) {
            res.setStatus(HttpServletResponse.SC_OK); // 200
            res.getWriter().write(gson.toJson(new ResponseMsg(RequestStats.getStats())));
            return;
        }

        // Special endpoint for health
        if ("/health".equals(servletPath)) {
            res.setStatus(HttpServletResponse.SC_OK); // 200
            res.getWriter().write(gson.toJson(new ResponseMsg("OK")));
            return;
        }

        // Metrics: the results of the core and analytics queries in one JSON
        if ("/metrics".equals(servletPath)) {
            handleMetrics(req, res);
            return;
        }

        // GET /skiers/{skierID}/stats (3 path parts); not counted in the GET counter, which is for the original endpoint
        if (urlPath != null && urlPath.endsWith("/stats")) {
            handleSkierStats(urlPath, req, res);
            return;
        }

        // else, servletPath == /skiers
        RequestStats.incrementGet(); // for stats

        // Check URL
        if (urlPath == null || urlPath.isEmpty()) {
            res.setStatus(HttpServletResponse.SC_NOT_FOUND); // 404
            res.getWriter().write(gson.toJson(new ResponseMsg("missing parameters")));
            return;
        }

        String[] urlParts = urlPath.split("/");

        if (!isUrlValid(urlParts)) {
            res.setStatus(HttpServletResponse.SC_BAD_REQUEST); // 400
            res.getWriter().write(gson.toJson(new ResponseMsg("invalid url")));
            return;
        }


        // Extract URL parameters, for HTTP response
        String resortID = urlParts[1];
        String seasonID = urlParts[3];
        String dayID = urlParts[5];
        String skierID = urlParts[7];

        // Create response
        res.setStatus(HttpServletResponse.SC_OK); // 200
        ResponseMsg response = new ResponseMsg(
                String.format("GET request processed for skier %s at resort %s, season %s, day %s",
                        skierID, resortID, seasonID, dayID)
        );

        res.getWriter().write(gson.toJson(response));
    }

    // ---------------------------------------------------------------- stats API (read from PostgreSQL)

    // GET /skiers/{skierID}/stats: the skier's totals from the persisted data.
    // Read-your-own-writes: the consumer writes in batches about once a second, so a ride from the last
    // second or so may not be in this answer yet (documented tradeoff: durable and simple, slightly stale).
    private void handleSkierStats(String urlPath, HttpServletRequest req, HttpServletResponse res) throws IOException {
        if (tooManyRequests(statsLimiter, req, res)) {
            return;
        }
        String[] parts = urlPath.split("/"); // ["", "123", "stats"]
        int skierId;
        try {
            if (parts.length != 3) {
                throw new NumberFormatException();
            }
            skierId = Integer.parseInt(parts[1]);
            if (skierId < 1 || skierId > 100_000) {
                throw new NumberFormatException();
            }
        } catch (NumberFormatException e) {
            res.setStatus(HttpServletResponse.SC_BAD_REQUEST); // 400
            res.getWriter().write(gson.toJson(new ResponseMsg("invalid url")));
            return;
        }
        if (statsDao == null) {
            res.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE); // 503
            res.getWriter().write(gson.toJson(new ResponseMsg("database not configured")));
            return;
        }
        try {
            Map<String, Object> stats = statsDao.skierStats(skierId);
            if (stats == null) {
                res.setStatus(HttpServletResponse.SC_NOT_FOUND); // 404
                res.getWriter().write(gson.toJson(new ResponseMsg("no rides recorded for skier " + skierId)));
                return;
            }
            res.setStatus(HttpServletResponse.SC_OK);
            res.getWriter().write(gson.toJson(stats));
        } catch (SQLException e) {
            res.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            res.setHeader("Retry-After", "5");
            res.getWriter().write(gson.toJson(new ResponseMsg("database unavailable")));
        }
    }

    // GET /metrics: runs the four core queries and the analytics queries, with the time each one took.
    // Optional parameters: skierID, resortID, dayID, start, end (ISO-8601 or epoch seconds), top (default 10).
    // Defaults: the skier with the most vertical, resort 1, its busiest day, the whole activity range.
    private void handleMetrics(HttpServletRequest req, HttpServletResponse res) throws IOException {
        if (tooManyRequests(metricsLimiter, req, res)) {
            return;
        }
        if (statsDao == null) {
            res.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            res.getWriter().write(gson.toJson(new ResponseMsg("database not configured")));
            return;
        }
        try {
            long begin = System.nanoTime();
            int resortId = intParam(req, "resortID", 1);
            int top = Math.max(1, Math.min(intParam(req, "top", 10), 1000));
            int skierId = intParam(req, "skierID", statsDao.topSkierId());
            int dayId = intParam(req, "dayID", statsDao.busiestDay(resortId));
            Instant[] range = statsDao.activityRange();
            Instant start = req.getParameter("start") != null ? StatsDao.parseInstant(req.getParameter("start"))
                    : (range == null ? Instant.EPOCH : range[0]);
            Instant end = req.getParameter("end") != null ? StatsDao.parseInstant(req.getParameter("end"))
                    : (range == null ? Instant.now() : range[1]);

            Map<String, Object> parameters = new LinkedHashMap<>();
            parameters.put("skierID", skierId);
            parameters.put("resortID", resortId);
            parameters.put("dayID", dayId);
            parameters.put("start", start.toString());
            parameters.put("end", end.toString());
            parameters.put("top", top);

            final int skier = skierId;
            Map<String, Object> core = new LinkedHashMap<>();
            core.put("skierStats", StatsDao.timed(() -> statsDao.skierStatsFresh(skier)));
            core.put("leaderboard", leaderboardSummary(resortId, dayId));
            core.put("resortsVisited", StatsDao.timed(() -> statsDao.resortsVisited(skier)));
            core.put("activeSkiers", StatsDao.timed(() -> statsDao.activeSkiers(start, end)));

            Map<String, Object> analytics = new LinkedHashMap<>();
            analytics.put("swipeRates", StatsDao.timed(() -> statsDao.swipeRates(60)));
            analytics.put("topSkiers", StatsDao.timed(() -> statsDao.topSkiers(top)));
            analytics.put("topResorts", StatsDao.timed(() -> statsDao.topResorts(top)));
            analytics.put("participation", StatsDao.timed(() -> statsDao.participation()));

            Map<String, Object> out = new LinkedHashMap<>();
            out.put("generatedAt", Instant.now().toString());
            out.put("server", SERVER_ID);
            out.put("parameters", parameters);
            out.put("coreQueries", core);
            out.put("analytics", analytics);
            out.put("cache", statsDao.cacheStats());
            out.put("readBreaker", statsDao.breakerStats());
            out.put("totalMs", Math.round((System.nanoTime() - begin) / 100_000.0) / 10.0);
            res.setStatus(HttpServletResponse.SC_OK);
            res.getWriter().write(gson.toJson(out));
        } catch (IllegalArgumentException e) {
            res.setStatus(HttpServletResponse.SC_BAD_REQUEST);
            res.getWriter().write(gson.toJson(new ResponseMsg(e.getMessage())));
        } catch (Exception e) {
            res.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            res.setHeader("Retry-After", "5");
            res.getWriter().write(gson.toJson(new ResponseMsg("database unavailable")));
        }
    }

    // 429 with Retry-After when this client used up its tokens. Behind the load balancer the client is the first
    // address of X-Forwarded-For (the LAST entry: the one the load balancer appended), otherwise the connection's address.
    private boolean tooManyRequests(RateLimiter limiter, HttpServletRequest req, HttpServletResponse res) throws IOException {
        String client = util.ClientAddress.of(java.util.Collections.list(req.getHeaders("X-Forwarded-For")), req.getRemoteAddr());
        if (limiter.tryAcquire(client)) {
            return false;
        }
        res.setStatus(429);
        res.setHeader("Retry-After", "1");
        res.getWriter().write(gson.toJson(new ResponseMsg("rate limit exceeded")));
        return true;
    }

    // the leaderboard query is timed for the full top 100; the answer shows the number of rows and the first ten
    private Map<String, Object> leaderboardSummary(int resortId, int dayId) throws Exception {
        Map<String, Object> timed = StatsDao.timed(() -> statsDao.leaderboard(resortId, dayId, 100));
        @SuppressWarnings("unchecked")
        List<Map<String, Object>> rows = (List<Map<String, Object>>) timed.get("result");
        Map<String, Object> summary = new LinkedHashMap<>();
        summary.put("rows", rows.size());
        summary.put("top10", rows.subList(0, Math.min(10, rows.size())));
        timed.put("result", summary);
        return timed;
    }

    private static int intParam(HttpServletRequest req, String name, int fallback) {
        String value = req.getParameter(name);
        if (value == null || value.isEmpty()) {
            return fallback;
        }
        try {
            return Integer.parseInt(value);
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("invalid " + name);
        }
    }

    @Override
    protected void doPost(HttpServletRequest req, HttpServletResponse res) throws ServletException, IOException {
        String servletPath = req.getServletPath();
        String urlPath = req.getPathInfo();


        res.setContentType("application/json");
        res.setCharacterEncoding("UTF-8");

        // for stats
        RequestStats.incrementPost();

        // Check URL
        if (urlPath == null || urlPath.isEmpty()) {
            res.setStatus(HttpServletResponse.SC_NOT_FOUND); // 404
            res.getWriter().write(gson.toJson(new ResponseMsg("missing parameters")));
            return;
        }

        String[] urlParts = urlPath.split("/");

        if (!isUrlValid(urlParts)) {
            res.setStatus(HttpServletResponse.SC_BAD_REQUEST); // 400
            res.getWriter().write(gson.toJson(new ResponseMsg("invalid url")));
            return;
        }


        // Parse JSON body
        try {
            StringBuilder jsonBody = new StringBuilder();
            BufferedReader reader = req.getReader();
            String line;
            while ((line = reader.readLine()) != null) {
                jsonBody.append(line);
            }

            // Gson uses reflection to create a LiftRide object
            LiftRide liftRide = gson.fromJson(jsonBody.toString(), LiftRide.class);

            if (liftRide == null || !isLiftRideValid(liftRide)) {
                res.setStatus(HttpServletResponse.SC_BAD_REQUEST); // 400
                res.getWriter().write(gson.toJson(new ResponseMsg("invalid JSON body")));
                return;
            }


            // Extract URL parameters, for HTTP response
            // resortID is rebuilt from the number, so "07" or "+7" become "7": it is part of the routing key
            // (resort.7), and a key with no matching queue would drop the message while the client sees 201
            // dayID and skierID are rebuilt from the number too ("007" and "7" are the same skier): the consumer keys its totals and
            // the live leaderboard on these strings, while PostgreSQL stores numbers, so a raw "007" would be a second row on the board
            String resortID = Integer.toString(Integer.parseInt(urlParts[1]));
            String seasonID = urlParts[3];
            String dayID = Integer.toString(Integer.parseInt(urlParts[5]));
            String skierID = Integer.toString(Integer.parseInt(urlParts[7]));
            String liftRideTime = Integer.toString(liftRide.getTime());
            String liftRideID = Integer.toString(liftRide.getLiftID());

            // create response
            res.setStatus(HttpServletResponse.SC_CREATED); // 201

            // Assignment 1: on each POST, return a 201 response
            /*
            ResponseMsg response = new ResponseMsg(
                    String.format("Lift ride recorded: skier %s, resort %s, season %s, day %s, time %s, lift %s",
                            skierID, resortID, seasonID, dayID, liftRideTime, liftRideID)
            );
            res.getWriter().write(gson.toJson(response));
            // tomcat will send this response automatically
             */

            // Assignment 2: looks up the lift's vertical and publishes an event to a queue
            LiftRideEvent event = new LiftRideEvent(
                    UUID.randomUUID().toString(),
                    resortID,
                    dayID,
                    skierID,
                    liftRideID,
                    liftVerticals.get(liftRide.getLiftID()), // liftID is already validated as 1-40
                    liftRide.getTime(),
                    Instant.now().toString(), // ISO-8601
                    SERVER_ID);
            String eventJson = gson.toJson(event);
            // ready to publish to Rabbit

            Channel channel = null;
            try {
                // borrow a channel and push

                channel = channelPool.borrowChannel();
                channel.basicPublish(EXCHANGE_NAME, QUEUE_PREFIX + resortID, null, eventJson.getBytes(StandardCharsets.UTF_8));

            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                publishFailed(res);
            } catch (IOException | TimeoutException | ShutdownSignalException e) {
                // ShutdownSignalException (unchecked) is thrown when the channel/connection closed under us
                publishFailed(res);
            } finally {
                channelPool.returnChannel(channel);
            }

        } catch (JsonSyntaxException e) {
            res.setStatus(HttpServletResponse.SC_BAD_REQUEST); // 400
            res.getWriter().write(gson.toJson(new ResponseMsg("invalid JSON format")));
        }
    }

    // the event could not be handed to the broker, so do not claim the ride was recorded
    private void publishFailed(HttpServletResponse res) throws IOException {
        res.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE); // 503
        res.getWriter().write(gson.toJson(new ResponseMsg("message broker unavailable")));
    }

    private static String resolveServerId() {
        try {
            return InetAddress.getLocalHost().getHostName();
        } catch (IOException e) {
            return "unknown";
        }
    }

    private boolean isUrlValid(String[] urlParts) {
        // urlParts = ["", "1", "seasons", "2019", "days", "1", "skiers", "123"]

        if (urlParts.length != 8) {
            return false;
        }

        try {
            // Check structure
            if (!urlParts[2].equals("seasons") ||
                    !urlParts[4].equals("days") ||
                    !urlParts[6].equals("skiers")) {
                return false;
            }

            // Validate numeric parameters
            int resortID = Integer.parseInt(urlParts[1]); // resortID
            if (resortID < 1 || resortID > 10) {
                return false;
            }

            Integer.parseInt(urlParts[3]); // seasonID
            int dayID = Integer.parseInt(urlParts[5]); // dayID: 1 to 366, as the concierge already requires
            if (dayID < 1 || dayID > 366) {
                return false;
            }

            int skierID = Integer.parseInt(urlParts[7]); // skierID
            if (skierID < 1 || skierID > 100_000) {
                return false;
            }

            return true;

        } catch (NumberFormatException e) {
            return false;
        }
    }

    private boolean isLiftRideValid(LiftRide liftRide) {
        // Basic validation
        return liftRide.getTime() > 0 &&
                liftRide.getTime() <= 360 && // Max 6 hours (360 minutes)
                liftRide.getLiftID() > 0 &&
                liftRide.getLiftID() <= 40; //
    }
}