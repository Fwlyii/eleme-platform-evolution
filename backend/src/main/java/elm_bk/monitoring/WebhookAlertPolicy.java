package elm_bk.monitoring;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Size;

public record WebhookAlertPolicy(
        boolean enabled,
        @Size(max = 500) String url,
        @Min(200) @Max(30000) int timeoutMs,
        @Size(max = 128) String secretHeader
) {
    public static WebhookAlertPolicy defaults(boolean enabled, String url) {
        return new WebhookAlertPolicy(enabled, url == null ? "" : url, 3000, "");
    }
}
