import com.google.gson.Gson;
import model.ResponseMsg;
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
 * that the concierge agent needs as a tool.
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
        if (!limiter.tryAcquire(client(req))) {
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
            int day = resolveDay(req.getParameter("day"), () -> dao.busiestDay(resortId));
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

    /**
     * The day to show. The busiest-day query (a GROUP BY over the resort's rows, not cached) runs ONLY when the caller gave no day:
     * passing it as the default argument of param() would run it on every request, even with ?day=, and defeat the leaderboard cache.
     * A day that is not a number, or is outside 1 to 366, is a bad parameter (400).
     */
    static int resolveDay(String value, java.util.concurrent.Callable<Integer> busiestDay) throws Exception {
        if (value == null || value.isEmpty()) {
            return busiestDay.call();
        }
        int day;
        try {
            day = Integer.parseInt(value);
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("invalid day");
        }
        if (day < 1 || day > 366) {
            throw new IllegalArgumentException("day must be 1 to 366");
        }
        return day;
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
        return util.ClientAddress.of(java.util.Collections.list(req.getHeaders("X-Forwarded-For")), req.getRemoteAddr());
    }

    private static String env(String name, String fallback) {
        String v = System.getenv(name);
        return v == null || v.isEmpty() ? fallback : v;
    }
}
