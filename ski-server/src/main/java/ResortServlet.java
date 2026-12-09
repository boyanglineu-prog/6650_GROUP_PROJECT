import com.google.gson.Gson;
import model.ResponseMsg;
import util.AgentAuth;
import util.RateLimiter;
import util.StatsDao;

import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.sql.SQLException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * GET /resorts/{resortID}/leaderboard?day=D&top=N : the top skiers of a resort on a day, from PostgreSQL (the same
 * query and 1 s cache as in /metrics). The live leaderboard stays a WebSocket; this is the request-and-response form
 * that the concierge agent needs as a tool. The agent sends X-Agent-Key and is not rate limited.
 */
public class ResortServlet extends HttpServlet {
    private final Gson gson = new Gson();
    private final RateLimiter limiter = new RateLimiter(
            Double.parseDouble(env("RESORT_RATE_PER_SEC", "50")), Integer.parseInt(env("RESORT_RATE_BURST", "100")));

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse res) throws ServletException, IOException {
        res.setContentType("application/json");
        res.setCharacterEncoding("UTF-8");
        String[] parts = req.getPathInfo() == null ? new String[0] : req.getPathInfo().split("/"); // ["", "3", "leaderboard"]
        int resortId;
        try {
            if (parts.length != 3 || !"leaderboard".equals(parts[2])) {
                throw new NumberFormatException();
            }
            resortId = Integer.parseInt(parts[1]);
            if (resortId < 1 || resortId > 10) {
                throw new NumberFormatException();
            }
        } catch (NumberFormatException e) {
            send(res, 404, new ResponseMsg("GET /resorts/{resortID}/leaderboard"));
            return;
        }
        if (!AgentAuth.isAgent(req) && !limiter.tryAcquire(client(req))) {
            res.setHeader("Retry-After", "1");
            send(res, 429, new ResponseMsg("rate limit exceeded"));
            return;
        }
        StatsDao dao = (StatsDao) getServletContext().getAttribute("statsDao");
        if (dao == null) {
            send(res, 503, new ResponseMsg("database not configured"));
            return;
        }
        try {
            int day = param(req, "day", dao.busiestDay(resortId));
            int top = Math.max(1, Math.min(param(req, "top", 10), 100));
            List<Map<String, Object>> rows = dao.leaderboard(resortId, day, 100); // one cached query for any top-N
            Map<String, Object> out = new LinkedHashMap<>();
            out.put("resortID", resortId);
            out.put("dayID", day);
            out.put("top", rows.subList(0, Math.min(top, rows.size())));
            send(res, 200, out);
        } catch (IllegalArgumentException e) {
            send(res, 400, new ResponseMsg(e.getMessage()));
        } catch (SQLException e) {
            res.setHeader("Retry-After", "5");
            send(res, 503, new ResponseMsg("database unavailable"));
        } catch (Exception e) {
            send(res, 500, new ResponseMsg("error"));
        }
    }

    private static int param(HttpServletRequest req, String name, int fallback) {
        String v = req.getParameter(name);
        if (v == null || v.isEmpty()) {
            return fallback;
        }
        try {
            return Integer.parseInt(v);
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("invalid " + name);
        }
    }

    private void send(HttpServletResponse res, int status, Object body) throws IOException {
        res.setStatus(status);
        res.getWriter().write(gson.toJson(body));
    }

    private static String client(HttpServletRequest req) {
        String f = req.getHeader("X-Forwarded-For");
        return f == null || f.isEmpty() ? req.getRemoteAddr() : f.split(",")[0].trim();
    }

    private static String env(String name, String fallback) {
        String v = System.getenv(name);
        return v == null || v.isEmpty() ? fallback : v;
    }
}
