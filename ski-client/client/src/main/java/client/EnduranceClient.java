package client;

import java.io.IOException;
import java.io.PrintWriter;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.time.Duration;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;

/**
 * Endurance load: sends swipes at a fixed rate for a fixed time, and keeps NO per-swipe records
 * (memory stays constant for hours; the normal client keeps one record per swipe).
 *
 *   java -cp target/ski-client-1.0-SNAPSHOT.jar client.EnduranceClient [threads] [swipesPerSecond] [seconds] [csvFile]
 *   defaults: 400 threads, 9000 swipes/s, 1800 s, endurance.csv
 *
 * Every 10 s it prints (and appends to the CSV) the interval's throughput, failures and latency percentiles.
 * The pacing is global: the threads take send slots from one shared clock, 1/rate seconds apart.
 */
public class EnduranceClient {
    private static final int REPORT_EVERY_S = 10;
    private static final int MAX_BUCKET_MS = 3_000; // latencies above this land in the last bucket

    private static final HttpClient HTTP = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(10))
            .build();

    // the interval's latency histogram, 1 ms buckets; emptied by the reporter every 10 s
    private static final LongAdder[] BUCKETS = new LongAdder[MAX_BUCKET_MS + 1];
    private static final LongAdder OK = new LongAdder();
    private static final LongAdder FAILED = new LongAdder();
    private static final AtomicLong MAX_MS = new AtomicLong();

    static {
        for (int i = 0; i < BUCKETS.length; i++) {
            BUCKETS[i] = new LongAdder();
        }
    }

    public static void main(String[] args) throws Exception {
        int threads = args.length > 0 ? Integer.parseInt(args[0]) : 400;
        int rate = args.length > 1 ? Integer.parseInt(args[1]) : 9_000;
        int seconds = args.length > 2 ? Integer.parseInt(args[2]) : 1_800;
        String csv = args.length > 3 ? args[3] : "endurance.csv";

        System.out.printf("Endurance: %d threads, target %d swipes/s, %d s (about %,d swipes)%n",
                threads, rate, seconds, (long) rate * seconds);

        long intervalNs = 1_000_000_000L / rate;
        long startNs = System.nanoTime();
        long endNs = startNs + seconds * 1_000_000_000L;
        AtomicLong nextSlot = new AtomicLong(startNs);

        Thread[] workers = new Thread[threads];
        for (int i = 0; i < threads; i++) {
            workers[i] = new Thread(() -> {
                while (true) {
                    long slot = nextSlot.getAndAdd(intervalNs);
                    if (slot >= endNs) {
                        return;
                    }
                    long wait = slot - System.nanoTime();
                    if (wait > 0) {
                        try {
                            Thread.sleep(wait / 1_000_000, (int) (wait % 1_000_000));
                        } catch (InterruptedException e) {
                            return;
                        }
                    } else if (wait < -1_000_000_000L) {
                        nextSlot.set(System.nanoTime()); // more than 1 s behind: do not catch up in one burst
                    }
                    send();
                }
            }, "sender-" + i);
            workers[i].setDaemon(true);
            workers[i].start();
        }

        try (PrintWriter out = new PrintWriter(Files.newBufferedWriter(Paths.get(csv)))) {
            out.println("t,elapsed_s,swipes_per_s,failed,p50_ms,p95_ms,p99_ms,max_ms");
            long totalOk = 0;
            long totalFailed = 0;
            for (int tick = 1; tick * REPORT_EVERY_S <= seconds; tick++) {
                Thread.sleep(Math.max(0, startNs / 1_000_000 + (long) tick * REPORT_EVERY_S * 1_000 - System.nanoTime() / 1_000_000));
                long ok = OK.sumThenReset();
                long failed = FAILED.sumThenReset();
                long[] counts = new long[BUCKETS.length];
                long total = 0;
                for (int i = 0; i < counts.length; i++) {
                    counts[i] = BUCKETS[i].sumThenReset();
                    total += counts[i];
                }
                long max = MAX_MS.getAndSet(0);
                totalOk += ok;
                totalFailed += failed;
                String line = String.format(Locale.ROOT, "%d,%d,%.0f,%d,%d,%d,%d,%d", System.currentTimeMillis() / 1000,
                        tick * REPORT_EVERY_S, ok / (double) REPORT_EVERY_S, failed,
                        percentile(counts, total, 0.50), percentile(counts, total, 0.95), percentile(counts, total, 0.99), max);
                out.println(line);
                out.flush();
                System.out.println(line);
            }
            for (Thread w : workers) {
                w.join(15_000);
            }
            totalOk += OK.sumThenReset();
            totalFailed += FAILED.sumThenReset();
            System.out.printf("Done: %,d ok, %,d failed%n", totalOk, totalFailed);
        }
    }

    private static void send() {
        SwipeMessage m = SwipeMessage.randomMessage();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(m.getUrl()))
                .header("Content-Type", "application/json")
                .timeout(Duration.ofSeconds(10))
                .POST(HttpRequest.BodyPublishers.ofString(m.getBody()))
                .build();
        long t0 = System.nanoTime();
        boolean ok = false;
        try {
            HttpResponse<Void> response = HTTP.send(request, HttpResponse.BodyHandlers.discarding());
            ok = response.statusCode() == 201;
        } catch (IOException e) {
            // counted as failed below
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        long ms = (System.nanoTime() - t0) / 1_000_000;
        BUCKETS[(int) Math.min(ms, MAX_BUCKET_MS)].increment();
        long seen;
        while (ms > (seen = MAX_MS.get()) && !MAX_MS.compareAndSet(seen, ms)) {
            // another thread raised the max first
        }
        (ok ? OK : FAILED).increment();
    }

    private static long percentile(long[] counts, long total, double share) {
        if (total == 0) {
            return 0;
        }
        long target = (long) Math.ceil(share * total);
        long seen = 0;
        for (int i = 0; i < counts.length; i++) {
            seen += counts[i];
            if (seen >= target) {
                return i;
            }
        }
        return counts.length - 1;
    }
}
