package elm_bk.monitoring;

public interface AlertCondition {
    String metric();
    double value(ApiMetrics.Snapshot snapshot);

    default double valueSince(ApiMetrics.Snapshot snapshot, int completedSeconds) {
        return value(snapshot);
    }
}
