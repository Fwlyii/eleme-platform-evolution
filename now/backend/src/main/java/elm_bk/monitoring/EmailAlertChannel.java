package elm_bk.monitoring;

import elm_bk.evolution.PolicyRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.mail.SimpleMailMessage;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.stereotype.Component;

import java.util.List;

@Component
@RequiredArgsConstructor
public class EmailAlertChannel implements AlertChannel {
    private static final String EMAIL_POLICY_KEY = "monitoring-email";

    private final JavaMailSender mail;
    private final PolicyRepository policies;

    @Value("${app.monitoring.email.enabled:false}")
    private boolean enabled;

    public EmailAlertPolicy policy() {
        return policies.get(
                EMAIL_POLICY_KEY,
                EmailAlertPolicy.class,
                new EmailAlertPolicy(enabled, List.of("ops@eleme.test"), "monitor@eleme.test")
        );
    }

    @Override
    public void send(MonitoringService.Alert alert) {
        var policy = policy();
        if (!policy.enabled()) {
            return;
        }
        var message = new SimpleMailMessage();
        message.setFrom(policy.from());
        message.setTo(policy.recipients().toArray(String[]::new));
        message.setSubject("[饿了么 API 告警] " + alert.metric() + " " + alert.endpoint());
        message.setText(
                "时间：" + alert.time()
                        + "\n接口：" + alert.endpoint()
                        + "\n监控指标：" + alert.metric()
                        + "\n当前值：" + alert.actual()
                        + "\n阈值：" + alert.threshold()
        );
        mail.send(message);
    }
}
