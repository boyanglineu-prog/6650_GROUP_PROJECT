package client;

/**
 * The ONE place that says where the server is: the environment variable SKI_HOST, and every client tool follows:
 * the swipes, the metrics call, the WebSocket subscribers and the echo test. There is no default (the load balancer's
 * address changes every time it is recreated). The run scripts set SKI_HOST from ALB_DNS in load-tests/nodes.env.
 *
 *   SKI_HOST examples:   <alb-dns-name>        (the load balancer, port 80)
 *                        34.222.37.253:8080    (one Tomcat node)
 *                        localhost:8080
 *
 * Optional per-run overrides (full URLs, only when the pieces really differ):
 *   SKI_BASE_URL  e.g. http://host/ski-servlet/
 *   SKI_WS_URL    e.g. ws://host/ski-servlet/leaderboard/
 */
final class Endpoints {
    private Endpoints() {
    }

    private static final String CONTEXT = "/ski-servlet";

    /** SKI_HOST; stops with a clear message if it is not set, so a stale address is never used by mistake. */
    private static String host() {
        String host = env("SKI_HOST", "");
        if (host.isEmpty()) {
            throw new IllegalStateException("The server address is not set: export SKI_HOST=<load balancer DNS name> "
                    + "(the run scripts do it from ALB_DNS in load-tests/nodes.env), or set SKI_BASE_URL and SKI_WS_URL.");
        }
        return host;
    }

    /** http://host/ski-servlet/  (always ends with a slash: paths are appended directly) */
    static String baseUrl() {
        return withSlash(envOrElse("SKI_BASE_URL", () -> "http://" + host() + CONTEXT));
    }

    /** ws://host/ski-servlet/leaderboard/  (the resort id is appended directly) */
    static String leaderboardWsUrl() {
        return withSlash(envOrElse("SKI_WS_URL", () -> "ws://" + host() + CONTEXT + "/leaderboard"));
    }

    /** ws://host/ski-servlet/echo */
    static String echoWsUrl() {
        return "ws://" + host() + CONTEXT + "/echo";
    }

    /** the metrics endpoint with its query string */
    static String metricsUrl(int top) {
        return baseUrl() + "metrics?top=" + top;
    }

    private static String withSlash(String url) {
        return url.endsWith("/") ? url : url + "/";
    }

    private static String envOrElse(String name, java.util.function.Supplier<String> fallback) {
        String value = System.getenv(name);
        return value == null || value.isEmpty() ? fallback.get() : value;
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isEmpty() ? fallback : value;
    }
}
