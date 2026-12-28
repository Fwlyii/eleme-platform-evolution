package elm_bk.points.domain;

import com.fasterxml.jackson.databind.annotation.JsonDeserialize;
import elm_bk.evolution.ExactIntegerDeserializer;
import jakarta.validation.constraints.*;
import java.math.BigDecimal;

public record PointsPolicy(@JsonDeserialize(using = ExactIntegerDeserializer.class)
                           @Min(1) @Max(100000) int pointsPerYuan,
                           @NotNull @DecimalMin("0") @DecimalMax("1") BigDecimal maxDiscountRate) {
    public static PointsPolicy defaults() {
        return new PointsPolicy(100, new BigDecimal("0.20"));
    }
}
