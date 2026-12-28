package elm_bk.loyalty.controller;

import elm_bk.loyalty.domain.LoyaltyPolicy;
import elm_bk.loyalty.domain.MembershipLevel;
import elm_bk.loyalty.domain.Promotion;
import elm_bk.loyalty.service.MarketingService;
import elm_bk.loyalty.service.MembershipPurchaseService;
import elm_bk.loyalty.service.MembershipService;
import elm_bk.result.HttpResult;
import elm_bk.service.CurrentUserService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PastOrPresent;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;

@RestController
@RequestMapping("/api/v1/loyalty")
@RequiredArgsConstructor
@PreAuthorize("hasAuthority('USER')")
public class LoyaltyController {
    private final CurrentUserService current;
    private final MembershipService memberships;
    private final MembershipPurchaseService purchases;
    private final MarketingService marketing;

    @GetMapping("/membership")
    public HttpResult<MembershipStatusView> membership() {
        return HttpResult.success(MembershipStatusView.from(memberships.status(current.requireUserId())));
    }

    @PostMapping("/membership")
    public HttpResult<MembershipStatusView> purchase(@Valid @RequestBody PurchaseRequest request) {
        return HttpResult.success(MembershipStatusView.from(
                purchases.purchase(current.requireUserId(), request.level(), request.requestKey(), request.expectedPrice())
        ));
    }

    @PutMapping("/birthday")
    public HttpResult<MembershipStatusView> birthday(@Valid @RequestBody BirthdayRequest request) {
        return HttpResult.success(MembershipStatusView.from(
                memberships.birthday(current.requireUserId(), request.birthday())
        ));
    }

    @PostMapping("/birthday-reward")
    public HttpResult<Void> birthdayReward() {
        memberships.claimBirthday(current.requireUserId());
        return HttpResult.success();
    }

    @PostMapping("/lottery/draw")
    public HttpResult<LotteryDrawView> draw(@Valid @RequestBody DrawRequest request) {
        return HttpResult.success(LotteryDrawView.from(
                memberships.draw(current.requireUserId(), request.requestKey())
        ));
    }

    @GetMapping("/lottery/records")
    public HttpResult<List<LotteryDrawView>> records() {
        return HttpResult.success(memberships.draws(current.requireUserId()).stream()
                .map(LotteryDrawView::from)
                .toList());
    }

    @GetMapping("/promotions")
    public HttpResult<List<Promotion>> promotions() {
        return HttpResult.success(marketing.activePromotions());
    }

    @GetMapping("/promotions/{id}/foods")
    public HttpResult<List<PromotionFoodView>> foods(@PathVariable long id) {
        return HttpResult.success(marketing.promotionFoods(id).stream()
                .map(PromotionFoodView::from)
                .toList());
    }

    public record MembershipStatusView(MembershipLevel level, LoyaltyPolicy.Tier tier, LocalDateTime expiresAt,
                                       LocalDate birthday, int remainingDraws, LoyaltyPolicy policy) {
        static MembershipStatusView from(MembershipService.Status status) {
            return new MembershipStatusView(
                    status.level(), status.tier(), status.expiresAt(),
                    status.birthday(), status.remainingDraws(), status.policy()
            );
        }
    }

    public record LotteryDrawView(long id, String requestKey, String level, String prizeName,
                                  int pointsAwarded, LocalDateTime createdAt) {
        static LotteryDrawView from(MembershipService.DrawSummary row) {
            return new LotteryDrawView(
                    row.id(), row.requestKey(), row.level(),
                    row.prizeName(), row.pointsAwarded(), row.createdAt()
            );
        }
    }

    public record PromotionFoodView(long id, long businessId, String foodName, BigDecimal foodPrice, String foodImg) {
        static PromotionFoodView from(MarketingService.PromotionFoodSummary row) {
            return new PromotionFoodView(
                    row.id(), row.businessId(), row.foodName(), row.foodPrice(), row.foodImg()
            );
        }
    }

    public record PurchaseRequest(@NotNull MembershipLevel level, @NotBlank String requestKey,
                                  @NotNull BigDecimal expectedPrice) {}

    public record DrawRequest(@NotBlank String requestKey) {}

    public record BirthdayRequest(@NotNull @PastOrPresent LocalDate birthday) {}
}
