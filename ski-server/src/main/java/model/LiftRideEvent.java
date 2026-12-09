package model;

public class LiftRideEvent {
    private final String eventId;
    private final String resortID;
    private final String dayID;
    private final String skierID;
    private final String liftID;
    private final int vertical;
    private final int time;
    private final String timestamp;
    private final String serverId;

    public LiftRideEvent(String eventId, String resortID, String dayID, String skierID, String liftID,
                         int vertical, int time, String timestamp, String serverId) {
        this.eventId = eventId;
        this.resortID = resortID;
        this.dayID = dayID;
        this.skierID = skierID;
        this.liftID = liftID;
        this.vertical = vertical;
        this.time = time;
        this.timestamp = timestamp;
        this.serverId = serverId;
    }
}
