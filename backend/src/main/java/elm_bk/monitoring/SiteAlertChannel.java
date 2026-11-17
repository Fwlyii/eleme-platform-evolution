package elm_bk.monitoring;

import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
@RequiredArgsConstructor
public class SiteAlertChannel implements AlertChannel {
    private final JdbcTemplate jdbc;
    @Value("${app.monitoring.site.enabled:true}")
    private boolean enabled;

    @Override
    public void send(MonitoringService.Alert alert) {
        if(!enabled)return;
        String content="API告警："+alert.endpoint()+"，"+alert.metric()+"="+alert.actual()+"，阈值="+alert.threshold();
        for(Long userId:jdbc.queryForList("SELECT user_id FROM user_authority WHERE authority_name='ADMIN'",Long.class))
            jdbc.update("INSERT INTO notification(user_id,notification_type,notification_content,audit_result,is_read,create_time,is_deleted) VALUES(?,7,?,0,0,CURRENT_TIMESTAMP,0)",userId,content);
    }
}
