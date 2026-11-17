package elm_bk.points.domain;

import jakarta.validation.constraints.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;

public record PointsRule(Long id,
                         @NotBlank @Size(max=100) String name,
                         @NotNull @Pattern(regexp="ORDER|REVIEW|ACTIVITY") String source,
                         @NotNull @DecimalMin("0") @DecimalMax("1000") BigDecimal pointsPerYuan,
                         @Min(0) @Max(1000000) int fixedPoints,
                         @NotNull @DecimalMin("0") @DecimalMax("1000000") BigDecimal minimumAmount,
                         @Min(1) @Max(3650) int validityDays,
                         @Min(0) @Max(100000) int priority,
                         LocalDateTime startsAt, LocalDateTime endsAt, boolean enabled) {
    public int calculate(BigDecimal amount) {
        return amount.multiply(pointsPerYuan).setScale(0, java.math.RoundingMode.DOWN)
                .add(BigDecimal.valueOf(fixedPoints)).min(BigDecimal.valueOf(10000000)).intValueExact();
    }
}
