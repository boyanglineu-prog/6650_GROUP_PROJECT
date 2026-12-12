import com.google.gson.reflect.TypeToken;
import redis.clients.jedis.Jedis;
import util.RedisCacheClient;
import util.ResultCache;
import util.TtlCache;
import util.RedisTtlCache;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

/*
 * Check of util.RedisTtlCache against a real Redis, and its behavior when Redis is down.
 *   docker run -d --rm --name rc-check -p 6390:6379 redis:7
 *   cd ski-server && mvn -q compile && mvn -q dependency:copy-dependencies -DoutputDirectory=<dir>
 *   CP="target/classes:<dir>/*"
 *   javac -cp "$CP" -d <out> tools/RedisCacheCheck.java && java -cp "<out>:$CP" RedisCacheCheck localhost 6390
 *   docker stop rc-check
 * Prints PASS/FAIL lines; the exit code is the number of failures.
 */
public class RedisCacheCheck {
    static int failures = 0;

    static void check(boolean ok, String what) {
        System.out.println((ok ? "PASS  " : "FAIL  ") + what);
        if (!ok) failures++;
    }

    static List<Map<String, Object>> board() {
        List<Map<String, Object>> rows = new ArrayList<>();
        for (int i = 1; i <= 3; i++) {
            Map<String, Object> r = new LinkedHashMap<>();
            r.put("rank", i);
            r.put("skierID", 1000L + i);
            r.put("vertical", 51000L * i);
            r.put("runs", 20 + i);
            rows.add(r);
        }
        return rows;
    }


    // ---- stampede protection: many requests for one missing key share one query
    static void stampede(ResultCache<String, Long> cache, String label) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(48);
        try {
            // 40 requests, a slow query: one load, everybody gets the value
            AtomicInteger loads = new AtomicInteger();
            long before = cache.getCoalesced();
            CountDownLatch go = new CountDownLatch(1);
            List<Future<Long>> fs = new ArrayList<>();
            for (int i = 0; i < 40; i++) {
                fs.add(pool.submit(() -> {
                    go.await();
                    return cache.get("hot", 5_000, () -> { loads.incrementAndGet(); Thread.sleep(300); return 7L; });
                }));
            }
            go.countDown();
            boolean all7 = true;
            for (Future<Long> f : fs) {
                Long v = f.get();
                all7 &= v != null && v == 7L;
            }
            check(loads.get() == 1 && all7, label + ": 40 concurrent misses run the query once (" + loads.get() + " load) and all get the value");
            check(cache.getCoalesced() - before == 39, label + ": the other 39 are counted as coalesced (" + (cache.getCoalesced() - before) + ")");

            // the query fails: the waiting requests get the same error, nothing is cached, the next request tries again
            AtomicInteger badLoads = new AtomicInteger();
            CountDownLatch go2 = new CountDownLatch(1);
            List<Future<String>> bad = new ArrayList<>();
            for (int i = 0; i < 20; i++) {
                bad.add(pool.submit(() -> {
                    go2.await();
                    try {
                        cache.get("bad", 5_000, () -> { badLoads.incrementAndGet(); Thread.sleep(150); throw new IllegalStateException("db down"); });
                        return "value";
                    } catch (IllegalStateException e) {
                        return "error";
                    }
                }));
            }
            go2.countDown();
            int errors = 0;
            for (Future<String> f : bad) {
                if ("error".equals(f.get())) errors++;
            }
            check(badLoads.get() == 1 && errors == 20, label + ": a failed query: one load, all 20 requests get the error");
            Long later = cache.get("bad", 5_000, () -> 9L);
            check(later != null && later == 9L, label + ": after a failure the next request loads again (the failure was not remembered)");

            // not found: shared, not cached
            AtomicInteger nilLoads = new AtomicInteger();
            CountDownLatch go3 = new CountDownLatch(1);
            List<Future<Long>> nil = new ArrayList<>();
            for (int i = 0; i < 20; i++) {
                nil.add(pool.submit(() -> {
                    go3.await();
                    return cache.get("nil", 5_000, () -> { nilLoads.incrementAndGet(); Thread.sleep(150); return null; });
                }));
            }
            go3.countDown();
            boolean allNull = true;
            for (Future<Long> f : nil) allNull &= f.get() == null;
            check(nilLoads.get() == 1 && allNull, label + ": a 'not found' is shared by the concurrent requests too");

            // different keys never wait for each other
            CountDownLatch slowStarted = new CountDownLatch(1);
            Future<Long> slow = pool.submit(() -> cache.get("slowkey", 5_000, () -> { slowStarted.countDown(); Thread.sleep(600); return 1L; }));
            slowStarted.await();
            long t0 = System.currentTimeMillis();
            cache.get("fastkey", 5_000, () -> 2L);
            long fastMs = System.currentTimeMillis() - t0;
            slow.get();
            check(fastMs < 300, label + ": another key is not held up by a slow one (" + fastMs + " ms)");
        } finally {
            pool.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        String host = args.length > 0 ? args[0] : "localhost";
        int port = args.length > 1 ? Integer.parseInt(args[1]) : 6390;
        try (Jedis j = new Jedis(host, port)) {
            j.flushAll();
        }

        // two "nodes": two clients, each with its own cache objects, but one Redis
        RedisCacheClient nodeA = new RedisCacheClient(host, port, null, 4);
        RedisCacheClient nodeB = new RedisCacheClient(host, port, null, 4);
        java.lang.reflect.Type lbType = new TypeToken<List<Map<String, Object>>>() { }.getType();
        RedisTtlCache<String, List<Map<String, Object>>> lbA = new RedisTtlCache<>(nodeA, "ski:lb:", lbType);
        RedisTtlCache<String, List<Map<String, Object>>> lbB = new RedisTtlCache<>(nodeB, "ski:lb:", lbType);
        AtomicInteger loads = new AtomicInteger();

        List<Map<String, Object>> first = lbA.get("3:12:100", 5_000, () -> { loads.incrementAndGet(); return board(); });
        check(loads.get() == 1 && first.size() == 3, "miss: the loader runs once and its result is returned");

        List<Map<String, Object>> second = lbB.get("3:12:100", 5_000, () -> { loads.incrementAndGet(); return board(); });
        check(loads.get() == 1, "another node reads the shared copy: the loader does not run again");
        check(lbB.getHits() == 1 && lbA.getMisses() == 1, "hit and miss counters are per node");
        String json1 = nodeA.gson().toJson(first);
        String json2 = nodeB.gson().toJson(second);
        check(json1.equals(json2) && !json2.contains(".0"), "whole numbers stay whole numbers through Redis (no 51000.0): " + json2.substring(0, 60));

        // the entry expires in Redis itself
        lbA.get("short", 300, () -> { loads.incrementAndGet(); return board(); });
        int afterShort = loads.get();
        Thread.sleep(500);
        lbB.get("short", 300, () -> { loads.incrementAndGet(); return board(); });
        check(loads.get() == afterShort + 1, "after the TTL the entry is gone and is loaded again");

        // not found is not cached
        AtomicInteger nulls = new AtomicInteger();
        for (int i = 0; i < 2; i++) {
            lbA.get("none", 5_000, () -> { nulls.incrementAndGet(); return null; });
        }
        check(nulls.get() == 2, "a null result (not found) is not cached");

        // an exception is not cached and is passed on
        boolean thrown = false;
        try {
            lbA.get("boom", 5_000, () -> { throw new IllegalStateException("db down"); });
        } catch (IllegalStateException e) {
            thrown = true;
        }
        check(thrown, "a loader exception is passed on");

        // a number cache
        RedisTtlCache<String, Long> activeA = new RedisTtlCache<>(nodeA, "ski:active:", Long.class);
        RedisTtlCache<String, Long> activeB = new RedisTtlCache<>(nodeB, "ski:active:", Long.class);
        activeA.get("1:2", 5_000, () -> 4242L);
        Long got = activeB.get("1:2", 5_000, () -> -1L);
        check(got != null && got == 4242L, "a Long value is shared between the nodes");

        // an unreadable entry is a miss, and is replaced
        try (Jedis j = new Jedis(host, port)) {
            j.set("ski:lb:garbage", "this is not json [");
        }
        AtomicInteger g = new AtomicInteger();
        lbA.get("garbage", 5_000, () -> { g.incrementAndGet(); return board(); });
        check(g.get() == 1, "an unreadable entry counts as a miss and the loader runs");

        stampede(new TtlCache<String, Long>(1000), "memory");
        stampede(new RedisTtlCache<String, Long>(nodeA, "ski:sf:", Long.class), "redis");

        nodeA.close();
        nodeB.close();

        // ---- Redis down: the loader (the database) answers, quickly, and the breaker stops the attempts
        RedisCacheClient dead = new RedisCacheClient("127.0.0.1", 1, null, 2);
        RedisTtlCache<String, List<Map<String, Object>>> lbDead = new RedisTtlCache<>(dead, "ski:lb:", lbType);
        AtomicInteger dbReads = new AtomicInteger();
        long t0 = System.currentTimeMillis();
        for (int i = 0; i < 10; i++) {
            List<Map<String, Object>> r = lbDead.get("k", 5_000, () -> { dbReads.incrementAndGet(); return board(); });
            if (r == null || r.size() != 3) {
                check(false, "Redis down: a request still got its answer");
            }
        }
        long took = System.currentTimeMillis() - t0;
        check(dbReads.get() == 10, "Redis down: every request still gets its answer from the loader");
        check("OPEN".equals(dead.stats().get("redisBreaker")), "Redis down: the breaker is open after repeated failures");
        check(((Number) dead.stats().get("redisSkipped")).longValue() >= 1, "Redis down: later requests skip Redis at once (redisSkipped)");
        check(took < 3_000, "Redis down: 10 requests took " + took + " ms, not 10 timeouts");
        dead.close();
        System.exit(failures);
    }
}
