package elm_bk.loyalty.service;

import elm_bk.exception.APIException;
import elm_bk.loyalty.domain.Promotion;
import elm_bk.loyalty.repository.LoyaltyRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDateTime;
import java.util.List;

@Service
@RequiredArgsConstructor
public class MarketingService {
    private static final BigDecimal MAX_ORDER_POINTS = BigDecimal.valueOf(10000000);

    private final LoyaltyRepository loyalty;
    private final MembershipService memberships;

    public int orderPoints(long userId, BigDecimal amount, BigDecimal baseRate, int fixedPoints,
                           Long orderId, LocalDateTime occurredAt) {
        var status = memberships.status(userId);
        var foods = orderId == null ? List.<Long>of() : loyalty.orderFoods(orderId);
        BigDecimal multiplier = loyalty.promotions().stream()
                .filter(promotion -> isActive(promotion, occurredAt))
                .filter(promotion -> status.level().ordinal() >= promotion.minimumLevel().ordinal())
                .filter(promotion -> amount.compareTo(promotion.minimumAmount()) >= 0)
                .filter(promotion -> promotion.maximumAmount() == null
                        || amount.compareTo(promotion.maximumAmount()) <= 0)
                .filter(promotion -> promotion.foodIds().isEmpty()
                        || foods.stream().anyMatch(promotion.foodIds()::contains))
                .findFirst()
                .map(Promotion::multiplier)
                .orElse(BigDecimal.ONE);
        return amount.multiply(baseRate)
                .multiply(status.tier().pointsPerYuan())
                .multiply(multiplier)
                .add(BigDecimal.valueOf(fixedPoints))
                .min(MAX_ORDER_POINTS)
                .setScale(0, RoundingMode.DOWN)
                .intValueExact();
    }

    public List<Promotion> allPromotions() {
        return loyalty.promotions();
    }

    public List<Promotion> activePromotions() {
        LocalDateTime now = LocalDateTime.now();
        return loyalty.promotions().stream()
                .filter(promotion -> isActive(promotion, now))
                .toList();
    }

    public Promotion requireActive(long id) {
        return activePromotions().stream()
                .filter(promotion -> promotion.id() == id)
                .findFirst()
                .orElseThrow(() -> new APIException("活动不存在或已结束"));
    }

    public List<PromotionFoodSummary> promotionFoods(long promotionId) {
        Promotion active = requireActive(promotionId);
        return loyalty.promotionFoods(active.foodIds()).stream()
                .map(PromotionFoodSummary::from)
                .toList();
    }

    public void save(Long id, Promotion promotion) {
        if (promotion.maximumAmount() != null
                && promotion.maximumAmount().compareTo(promotion.minimumAmount()) < 0) {
            throw new APIException("金额区间上限不能低于下限");
        }
        if (promotion.startsAt() != null && promotion.endsAt() != null
                && !promotion.endsAt().isAfter(promotion.startsAt())) {
            throw new APIException("活动结束时间必须晚于开始时间");
        }
        if (promotion.foodIds().stream().distinct().count() != promotion.foodIds().size()) {
            throw new APIException("指定商品不能重复");
        }
        loyalty.savePromotion(id, promotion);
    }

    public void delete(long id) {
        loyalty.deletePromotion(id);
    }

    private boolean isActive(Promotion promotion, LocalDateTime now) {
        return promotion.enabled()
                && (promotion.startsAt() == null || !now.isBefore(promotion.startsAt()))
                && (promotion.endsAt() == null || now.isBefore(promotion.endsAt()));
    }

    public record PromotionFoodSummary(long id, long businessId, String foodName,
                                       BigDecimal foodPrice, String foodImg) {
        static PromotionFoodSummary from(LoyaltyRepository.PromotionFood row) {
            return new PromotionFoodSummary(
                    row.id(), row.businessId(), row.foodName(), row.foodPrice(), row.foodImg()
            );
        }
    }
}
