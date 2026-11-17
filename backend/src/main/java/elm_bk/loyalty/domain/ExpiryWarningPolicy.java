package elm_bk.loyalty.domain;

import jakarta.validation.constraints.*;

public record ExpiryWarningPolicy(boolean enabled,@Min(1) @Max(365) int daysAhead,
                                  @Min(1) @Max(1440) int intervalMinutes,
                                  @NotBlank @Size(max=300) String template) {
    public static ExpiryWarningPolicy defaults(){return new ExpiryWarningPolicy(true,3,60,"您有{points}积分将于{expiresAt}到期，请及时使用。");}
}
