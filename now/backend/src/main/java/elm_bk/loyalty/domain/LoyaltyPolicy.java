package elm_bk.loyalty.domain;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.math.BigDecimal;
import java.util.List;

public record LoyaltyPolicy(@NotNull @Size(min=4,max=4) List<@NotNull @Valid Tier> tiers,
                            @Min(1) @Max(3650) int rewardValidityDays,
                            @Min(1) @Max(3650) int lotteryValidityDays,
                            @NotNull @Size(min=1,max=100) List<@NotNull @Valid Prize> prizes) {
    public Tier tier(MembershipLevel level) {
        return tiers.stream().filter(tier -> tier.level()==level).findFirst().orElseThrow();
    }

    public static LoyaltyPolicy defaults() {
        return new LoyaltyPolicy(List.of(
                new Tier(MembershipLevel.NORMAL,"普通用户",BigDecimal.ZERO,BigDecimal.ZERO,new BigDecimal("0.1"),0,0,0,20),
                new Tier(MembershipLevel.SILVER,"白银会员",new BigDecimal("9.90"),new BigDecimal("1000"),new BigDecimal("0.5"),100,1,5,50),
                new Tier(MembershipLevel.GOLD,"黄金会员",new BigDecimal("29.90"),new BigDecimal("5000"),BigDecimal.ONE,200,2,10,100),
                new Tier(MembershipLevel.DIAMOND,"钻石会员",new BigDecimal("59.90"),new BigDecimal("10000"),new BigDecimal("1.5"),300,3,15,200)),30,15,
                List.of(new Prize(MembershipLevel.SILVER,"50积分",50,BigDecimal.ONE,2000),
                        new Prize(MembershipLevel.SILVER,"100积分",100,BigDecimal.ONE,1000),
                        new Prize(MembershipLevel.SILVER,"150积分",150,BigDecimal.ONE,500),
                        new Prize(MembershipLevel.SILVER,"可用积分翻倍",0,new BigDecimal("2"),500),
                        new Prize(MembershipLevel.SILVER,"谢谢参与",0,BigDecimal.ONE,6000),
                        new Prize(MembershipLevel.GOLD,"100积分",100,BigDecimal.ONE,4000),
                        new Prize(MembershipLevel.GOLD,"200积分",200,BigDecimal.ONE,2000),
                        new Prize(MembershipLevel.GOLD,"可用积分翻倍",0,new BigDecimal("2"),1000),
                        new Prize(MembershipLevel.GOLD,"谢谢参与",0,BigDecimal.ONE,3000),
                        new Prize(MembershipLevel.DIAMOND,"200积分",200,BigDecimal.ONE,5000),
                        new Prize(MembershipLevel.DIAMOND,"300积分",300,BigDecimal.ONE,2000),
                        new Prize(MembershipLevel.DIAMOND,"可用积分翻倍",0,new BigDecimal("2"),1500),
                        new Prize(MembershipLevel.DIAMOND,"谢谢参与",0,BigDecimal.ONE,1500)));
    }

    public record Tier(@NotNull MembershipLevel level,@NotBlank @Size(max=30) String name,
                       @NotNull @DecimalMin("0") @DecimalMax("100000") BigDecimal price,
                       @NotNull @DecimalMin("0") @DecimalMax("1000000") BigDecimal creditLimit,
                       @NotNull @DecimalMin("0") @DecimalMax("1000") BigDecimal pointsPerYuan,
                       @Min(0) @Max(1000000) int signupPoints,@Min(0) @Max(100) int monthlyDraws,
                       @Min(0) @Max(1000000) int behaviorPoints,@Min(0) @Max(1000000) int birthdayPoints) {}
    public record Prize(@NotNull MembershipLevel level,@NotBlank @Size(max=100) String name,
                        @Min(0) @Max(1000000) int points,
                        @NotNull @DecimalMin("1") @DecimalMax("10") BigDecimal multiplier,
                        @Min(1) @Max(10000) int probabilityBps) {}
}
