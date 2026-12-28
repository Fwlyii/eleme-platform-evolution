package elm_bk.monitoring;

public interface AlertChannel {
    void send(MonitoringService.Alert alert);
}
