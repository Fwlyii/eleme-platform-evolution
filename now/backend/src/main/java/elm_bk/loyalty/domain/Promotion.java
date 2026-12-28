package elm_bk.loyalty.domain;

import jakarta.validation.constraints.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

public record Promotion(Long id,@NotBlank @Size(max=100) String name,@NotNull @Size(max=500) String description,
                        @NotNull MembershipLevel minimumLevel,
                        @NotNull @DecimalMin("0") @DecimalMax("1000000") BigDecimal minimumAmount,
                        @DecimalMin("0") @DecimalMax("1000000") BigDecimal maximumAmount,
                        @NotNull @Size(max=100) List<@NotNull @Positive Long> foodIds,
                        @NotNull @DecimalMin("1") @DecimalMax("100") BigDecimal multiplier,
                        @Min(0) @Max(100000) int priority,LocalDateTime startsAt,LocalDateTime endsAt,boolean enabled) {
    public boolean active(LocalDateTime time) {
        return enabled && (startsAt==null || !time.isBefore(startsAt)) && (endsAt==null || time.isBefore(endsAt));
    }
}
