package elm_bk.monitoring;

public interface AlertCondition {
    String metric();
    double value(ApiMetrics.Snapshot snapshot);
}
