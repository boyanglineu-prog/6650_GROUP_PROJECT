import com.google.gson.Gson;
import com.google.gson.JsonSyntaxException;
import model.ResponseMsg;
import util.ConciergeService;
import util.ConciergeService.Outcome;
import util.ConciergeService.Req;

import javax.servlet.AsyncContext;
import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.BufferedReader;
import java.io.IOException;
import java.sql.SQLException;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * The HTTP front door of the SkiTrak Concierge (the WebSocket front door is ConciergeSocket; both use ConciergeService):
 *
 *   POST /concierge          body {"skierID":123,"friendID":456,"question":"..."}   (kind "recap" needs no question)
 *     the job row is inserted and the job message published (queue concierge.jobs, ConciergeService.submit).
 *     default: the request is held (startAsync, no thread) until the agent has written the answer: 200 with the
 *     answer (maybe degraded), or 504 after CONCIERGE_WAIT_MS.
 *     POST /concierge?async=true answers 202 with the job id at once.
 *   GET /concierge/{jobId}   the job row (status queued / running / done / failed)
 *   GET /concierge/status    queue depth and the waiter's counters
 */
public class ConciergeServlet extends HttpServlet {
    private final Gson gson = new Gson();

    @Override
    public void init() throws ServletException {
        ConciergeService.start();
    }

    @Override
    public void destroy() {
        ConciergeService.stop();
    }

    @Override
    protected void doPost(HttpServletRequest req, HttpServletResponse res) throws ServletException, IOException {
        res.setContentType("application/json");
        res.setCharacterEncoding("UTF-8");
        String path = req.getPathInfo();
        if (path != null && !path.equals("/")) {
            send(res, 404, new ResponseMsg("POST /concierge"));
            return;
        }
        ConciergeService svc = ConciergeService.get();
        if (svc == null || !svc.ready()) {
            send(res, 503, new ResponseMsg("concierge not configured"));
            return;
        }
        Req body;
        try {
            body = gson.fromJson(readBody(req), Req.class);
        } catch (JsonSyntaxException e) {
            send(res, 400, new ResponseMsg("invalid JSON body"));
            return;
        }
        boolean async = "true".equals(req.getParameter("async"));
        Outcome o = svc.submit(client(req), body, !async);
        if (!o.ok()) {
            if (o.retryAfterSec > 0) {
                res.setHeader("Retry-After", Integer.toString(o.retryAfterSec));
            }
            send(res, o.code, new ResponseMsg(o.message));
            return;
        }
        if (async) {
            Map<String, Object> out = new LinkedHashMap<>();
            out.put("jobId", o.jobId);
            out.put("status", "queued");
            out.put("poll", req.getContextPath() + "/concierge/" + o.jobId);
            res.setHeader("Location", req.getContextPath() + "/concierge/" + o.jobId);
            send(res, 202, out);
            return;
        }
        AsyncContext ctx = req.startAsync(); // the request thread goes back to Tomcat; the waiter completes the response
        svc.waiter().register(o.jobId, ctx);
    }

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse res) throws ServletException, IOException {
        res.setContentType("application/json");
        res.setCharacterEncoding("UTF-8");
        ConciergeService svc = ConciergeService.get();
        String path = req.getPathInfo();
        if (svc == null) {
            send(res, 503, new ResponseMsg("concierge not configured"));
            return;
        }
        if (path != null && path.equals("/status")) {
            send(res, 200, svc.status());
            return;
        }
        if (!svc.ready()) {
            send(res, 503, new ResponseMsg("concierge not configured"));
            return;
        }
        if (path == null || path.length() < 2 || path.indexOf('/', 1) >= 0) {
            send(res, 404, new ResponseMsg("GET /concierge/{jobId}"));
            return;
        }
        try {
            Map<String, Object> job = svc.store().get(path.substring(1));
            if (job == null) {
                send(res, 404, new ResponseMsg("no such job"));
                return;
            }
            send(res, 200, job);
        } catch (SQLException e) {
            res.setHeader("Retry-After", "2");
            send(res, 503, new ResponseMsg("database unavailable"));
        }
    }

    private void send(HttpServletResponse res, int status, Object body) throws IOException {
        res.setStatus(status);
        res.getWriter().write(gson.toJson(body));
    }

    private static String readBody(HttpServletRequest req) throws IOException {
        StringBuilder sb = new StringBuilder();
        BufferedReader reader = req.getReader();
        char[] buf = new char[1024];
        int n;
        while ((n = reader.read(buf)) > 0) {
            sb.append(buf, 0, n);
            if (sb.length() > 8_192) {
                throw new JsonSyntaxException("body too large");
            }
        }
        return sb.toString();
    }

    private static String client(HttpServletRequest req) {
        String f = req.getHeader("X-Forwarded-For");
        return f == null || f.isEmpty() ? req.getRemoteAddr() : f.split(",")[0].trim();
    }
}
