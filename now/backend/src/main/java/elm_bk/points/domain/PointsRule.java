package elm_bk.points.domain;

import com.fasterxml.jackson.databind.annotation.JsonDeserialize;
import elm_bk.evolution.ExactIntegerDeserializer;
import jakarta.validation.constraints.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;

public record PointsRule(Long id,
                         @NotBlank @Size(max=100) String name,
                         @NotNull @Pattern(regexp="ORDER|REVIEW|ACTIVITY") String source,
                         @NotNull @DecimalMin("0") @DecimalMax("1000") BigDecimal pointsPerYuan,
                         @JsonDeserialize(using = ExactIntegerDeserializer.class)
                         @NotNull @Min(0) @Max(1000000) Integer fixedPoints,
                         @NotNull @DecimalMin("0") @DecimalMax("1000000") BigDecimal minimumAmount,
                         @JsonDeserialize(using = ExactIntegerDeserializer.class)
                         @NotNull @Min(1) @Max(3650) Integer validityDays,
                         @JsonDeserialize(using = ExactIntegerDeserializer.class)
                         @NotNull @Min(0) @Max(100000) Integer priority,
                         LocalDateTime startsAt, LocalDateTime endsAt, @NotNull Boolean enabled) {
    public int calculate(BigDecimal amount) {
        return amount.multiply(pointsPerYuan).setScale(0, java.math.RoundingMode.DOWN)
                .add(BigDecimal.valueOf(fixedPoints)).min(BigDecimal.valueOf(10000000)).intValueExact();
    }
}
