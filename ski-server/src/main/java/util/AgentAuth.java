package util;

import javax.servlet.http.HttpServletRequest;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

/**
 * The concierge agent calls the stats and leaderboard endpoints as tools. All its calls come from one address
 * (behind the load balancer even the same address as every other client), so the rate limiter cannot tell it apart.
 * It proves who it is with a shared secret in the header X-Agent-Key. Off when AGENT_KEY is not set.
 */
public final class AgentAuth {
    private static final byte[] KEY = System.getenv("AGENT_KEY") == null
            ? new byte[0] : System.getenv("AGENT_KEY").getBytes(StandardCharsets.UTF_8);

    private AgentAuth() {
    }

    public static boolean isAgent(HttpServletRequest req) {
        if (KEY.length == 0) {
            return false;
        }
        String sent = req.getHeader("X-Agent-Key");
        return sent != null && MessageDigest.isEqual(KEY, sent.getBytes(StandardCharsets.UTF_8)); // constant-time compare
    }
}
