package elm_bk.monitoring;

import com.fasterxml.jackson.databind.ObjectMapper;
import elm_bk.evolution.PolicyRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;

@Component
@RequiredArgsConstructor
@Slf4j
public class WebhookAlertChannel implements AlertChannel {
    private static final String WEBHOOK_POLICY_KEY = "monitoring-webhook";

    private final PolicyRepository policies;
    private final ObjectMapper json;
    private final HttpClient httpClient = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    @Value("${app.monitoring.webhook.enabled:false}")
    private boolean enabled;

    @Value("${app.monitoring.webhook.url:}")
    private String defaultUrl;

    public WebhookAlertPolicy policy() {
        return policies.get(
                WEBHOOK_POLICY_KEY,
                WebhookAlertPolicy.class,
                WebhookAlertPolicy.defaults(enabled, defaultUrl)
        );
    }

    @Override
    public void send(MonitoringService.Alert alert) {
        var policy = policy();
        if (!policy.enabled() || policy.url() == null || policy.url().isBlank()) {
            return;
        }
        URI target = URI.create(policy.url().trim());
        String scheme = target.getScheme();
        if (!"http".equalsIgnoreCase(scheme) && !"https".equalsIgnoreCase(scheme)) {
            throw new IllegalArgumentException("Webhook URL must use http or https");
        }
        try {
            Map<String, Object> payload = new LinkedHashMap<>();
            payload.put("time", alert.time().toString());
            payload.put("endpoint", alert.endpoint());
            payload.put("metric", alert.metric());
            payload.put("actual", alert.actual());
            payload.put("threshold", alert.threshold());
            String body = json.writeValueAsString(payload);

            var requestBuilder = HttpRequest.newBuilder(target)
                    .timeout(Duration.ofMillis(Math.max(200, policy.timeoutMs())))
                    .header("Content-Type", "application/json; charset=utf-8")
                    .POST(HttpRequest.BodyPublishers.ofString(body, StandardCharsets.UTF_8));
            if (policy.secretHeader() != null && !policy.secretHeader().isBlank()) {
                requestBuilder.header("X-Alert-Token", policy.secretHeader().trim());
            }

            HttpResponse<String> response = httpClient.send(
                    requestBuilder.build(),
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
            );
            if (response.statusCode() >= 400) {
                throw new IllegalStateException("Webhook returned HTTP " + response.statusCode());
            }
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Webhook notification interrupted", exception);
        } catch (Exception exception) {
            if (exception instanceof RuntimeException runtime) {
                throw runtime;
            }
            throw new IllegalStateException("Webhook notification failed: " + exception.getMessage(), exception);
        }
    }
}
