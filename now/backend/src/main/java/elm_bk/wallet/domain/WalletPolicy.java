package elm_bk.wallet.domain;

import com.fasterxml.jackson.databind.annotation.JsonDeserialize;
import elm_bk.evolution.ExactIntegerDeserializer;
import jakarta.validation.constraints.*;
import java.math.BigDecimal;

public record WalletPolicy(
        @NotNull @DecimalMin("0.01") @DecimalMax("1000000") BigDecimal rechargeThreshold,
        @NotNull @DecimalMin("0") @DecimalMax("1") BigDecimal rewardRate,
        @NotNull @DecimalMin("0") @DecimalMax("0.5") BigDecimal withdrawalFeeRate,
        @NotNull @DecimalMin("0") @DecimalMax("100000") BigDecimal memberCreditLimit,
        @JsonDeserialize(using = ExactIntegerDeserializer.class)
        @NotNull(message = "请填写免息天数") @Min(0) @Max(365) Integer graceDays,
        @NotNull @DecimalMin("0") @DecimalMax("0.01") BigDecimal dailyInterestRate) {
    public static WalletPolicy defaults() {
        return new WalletPolicy(new BigDecimal("1000.00"), new BigDecimal("0.10"),
                new BigDecimal("0.10"), new BigDecimal("1000.00"), 30, new BigDecimal("0.0005"));
    }
}
