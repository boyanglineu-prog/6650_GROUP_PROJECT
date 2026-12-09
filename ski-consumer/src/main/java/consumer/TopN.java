package consumer;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;

/**
 * The top-N skiers of one (resort, day), highest vertical first.
 * One instance per leaderboard. A lock per instance keeps each update atomic.
 *
 * Two structures describe the same entries and always change together:
 *  - bySkier: skierID -> entry, to find a skier in O(1)
 *  - ranked:  the entries kept sorted by ORDER, so adding, removing and the worst place cost O(log N)
 */
public class TopN {
    public static class Entry {
        public final String skierID;
        public final long vertical;

        Entry(String skierID, long vertical) {
            this.skierID = skierID;
            this.vertical = vertical;
        }
    }

    // vertical descending, ties broken by skierID so the order is always the same
    // (two different skiers never compare as equal, so the TreeSet never drops one)
    private static final Comparator<Entry> ORDER = (a, b) -> {
        int byVertical = Long.compare(b.vertical, a.vertical);
        return byVertical != 0 ? byVertical : a.skierID.compareTo(b.skierID);
    };

    private final int capacity;
    private final Map<String, Entry> bySkier = new HashMap<>();
    private final TreeSet<Entry> ranked = new TreeSet<>(ORDER);

    public TopN(int capacity) {
        this.capacity = capacity;
    }

    /**
     * Offer a skier's new running total.
     * Returns true if the standings changed (the skier entered the top N, or moved/improved inside it).
     */
    public synchronized boolean update(String skierID, long total) {
        Entry existing = bySkier.get(skierID);

        if (existing != null) {
            if (existing.vertical >= total) {
                return false; // nothing changed (or a stale, lower total arrived late): never go backwards
            }
            // Entry is immutable, so replace it: remove the old one while it still matches its stored position
            ranked.remove(existing);
            put(new Entry(skierID, total));
            return true;
        }

        Entry candidate = new Entry(skierID, total);
        if (ranked.size() < capacity) {
            put(candidate);
            return true;
        }

        // full: the newcomer must beat the current last place
        Entry last = ranked.last();
        if (ORDER.compare(candidate, last) < 0) {
            ranked.pollLast();
            bySkier.remove(last.skierID);
            put(candidate);
            return true;
        }
        return false;
    }

    private void put(Entry entry) {
        ranked.add(entry);
        bySkier.put(entry.skierID, entry);
    }

    /** A copy, best first, safe to read while other threads keep updating. */
    public synchronized List<Entry> snapshot() {
        return new ArrayList<>(ranked);
    }
}
