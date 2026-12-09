package consumer;

import com.google.gson.Gson;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Turns swipe events into standings:
 * per-skier vertical for (resort, day), and a top-N per (resort, day).
 *
 * Safe to call from several threads. Events of one resort always come from one consumer thread,
 * so they are applied in order.
 */
public class Aggregator {
    // JSON sent to the WebSocket servers (same shape the subscribers already parse)
    private static class Row {
        int rank;
        String skierID;
        long vertical;
    }

    private static class Leaderboard {
        String resortID;
        String dayID;
        String serverTimestamp;
        List<Row> top;
    }

    private final Gson gson = new Gson();
    private final int topN;
    private final int dedupeCapacity;

    private final ConcurrentHashMap<String, Long> skierVertical = new ConcurrentHashMap<>();        // resort:day:skier
    private final ConcurrentHashMap<String, TopN> resortLeaderboards = new ConcurrentHashMap<>();   // resort:day
    private final ConcurrentHashMap<String, Map<String, Boolean>> seenEvents = new ConcurrentHashMap<>(); // resort

    private volatile DbWriters dbWriter; // optional: every accepted swipe is also buffered for PostgreSQL

    private final AtomicLong swipesProcessed = new AtomicLong();
    private final AtomicLong duplicates = new AtomicLong();
    private final AtomicLong leaderboardChanges = new AtomicLong();

    public Aggregator(int topN, int dedupeCapacity) {
        this.topN = topN;
        this.dedupeCapacity = dedupeCapacity;
    }

    /** Persist every accepted swipe through this writer (null = memory only). */
    public void setDbWriter(DbWriters writer) {
        this.dbWriter = writer;
    }

    /** Change the database writer's batch size / flush interval (null = keep); returns its counters, empty when there is no writer. */
    public Map<String, Object> configureDb(Integer batchSize, Integer flushMs) {
        DbWriters writer = dbWriter;
        if (writer == null) {
            return Collections.emptyMap();
        }
        writer.configure(batchSize, flushMs);
        return writer.status();
    }

    /** Move up to max swipes from the dead-letter queue back to the database writers; -1 when there is no database. */
    public int replayDlq(int max) {
        DbWriters writer = dbWriter;
        return writer == null ? -1 : writer.replayDlq(max);
    }

    /** Counters of the database writer, empty when there is none. */
    public Map<String, Object> dbStatus() {
        DbWriters writer = dbWriter;
        return writer == null ? Collections.emptyMap() : writer.status();
    }

    /**
     * Apply one swipe.
     * Returns the leaderboard JSON if the top-N changed (so it must be broadcast), otherwise null.
     * Calling it twice with the same eventId counts the swipe once.
     */
    public String process(SwipeEvent event) {
        Map<String, Boolean> seen = seenEvents.computeIfAbsent(event.resortID, k -> newDedupeCache());
        if (seen.containsKey(event.eventId)) {
            duplicates.incrementAndGet(); // a redelivery of something already counted
            return null;
        }

        String skierKey = event.resortID + ":" + event.dayID + ":" + event.skierID;
        long total = skierVertical.merge(skierKey, (long) event.vertical, Long::sum); // atomic add, returns the new total

        TopN top = resortLeaderboards.computeIfAbsent(event.resortID + ":" + event.dayID, k -> new TopN(topN));
        boolean changed = top.update(event.skierID, total);

        DbWriters writer = dbWriter;
        if (writer != null) {
            writer.add(event); // only in-memory sums; the writer flushes in batches
        }

        seen.put(event.eventId, Boolean.TRUE); // remembered only after it was applied
        swipesProcessed.incrementAndGet();

        if (!changed) {
            return null;
        }
        leaderboardChanges.incrementAndGet();
        return toJson(event.resortID, event.dayID, top.snapshot());
    }

    // remembers the most recent eventIds only: a redelivery arrives soon after the original
    private Map<String, Boolean> newDedupeCache() {
        return Collections.synchronizedMap(new LinkedHashMap<String, Boolean>(1024, 0.75f, false) {
            @Override
            protected boolean removeEldestEntry(Map.Entry<String, Boolean> eldest) {
                return size() > dedupeCapacity;
            }
        });
    }

    private String toJson(String resortID, String dayID, List<TopN.Entry> entries) {
        Leaderboard board = new Leaderboard();
        board.resortID = resortID;
        board.dayID = dayID;
        board.serverTimestamp = Instant.now().toString();
        board.top = new ArrayList<>();
        int rank = 1;
        for (TopN.Entry entry : entries) {
            Row row = new Row();
            row.rank = rank++;
            row.skierID = entry.skierID;
            row.vertical = entry.vertical;
            board.top.add(row);
        }
        return gson.toJson(board);
    }

    /** Forget everything: totals, standings, remembered eventIds and counters. Call it between test runs only. */
    public void reset() {
        skierVertical.clear();
        resortLeaderboards.clear();
        seenEvents.clear();
        swipesProcessed.set(0);
        duplicates.set(0);
        leaderboardChanges.set(0);
        DbWriters writer = dbWriter;
        if (writer != null) {
            writer.reset();
        }
    }

    public long getSwipesProcessed() {
        return swipesProcessed.get();
    }

    public long getDuplicates() {
        return duplicates.get();
    }

    public long getLeaderboardChanges() {
        return leaderboardChanges.get();
    }

    public int getTrackedSkiers() {
        return skierVertical.size();
    }
}
