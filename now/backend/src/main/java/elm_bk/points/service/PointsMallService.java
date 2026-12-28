package elm_bk.points.service;

import elm_bk.evolution.RequestKeys;
import elm_bk.exception.APIException;
import elm_bk.points.repository.PointsMallRepository;
import java.time.LocalDateTime;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
public class PointsMallService {
    private final PointsMallRepository mall;
    private final PointsService points;

    public List<ProductView> products(boolean includeDisabled) {
        return mall.products(includeDisabled).stream()
                .map(item -> new ProductView(item.id(), item.name(), item.pointsCost(), item.stock(), item.enabled()))
                .toList();
    }

    public List<RedemptionView> history(long userId) {
        return mall.history(userId).stream().map(RedemptionView::from).toList();
    }

    public record ProductView(long id, String name, int pointsCost, int stock, boolean enabled) {}

    public record RedemptionView(long id, long productId, long addressId, String productName,
                                 int pointsCost, String addressSnapshot, LocalDateTime createdAt) {
        static RedemptionView from(PointsMallRepository.Redemption row) {
            return new RedemptionView(row.id(), row.productId(), row.addressId(), row.productName(),
                    row.pointsCost(), row.addressSnapshot(), row.createdAt());
        }
    }

    @Transactional
    public RedemptionView redeem(long userId, long productId, long addressId, String requestKey) {
        return redeem(userId, productId, addressId, requestKey, null);
    }

    public record ProductConfirmation(String name, int pointsCost) {}

    @Transactional
    public RedemptionView redeem(long userId, long productId, long addressId, String requestKey,
                                 ProductConfirmation confirmation) {
        String key = RequestKeys.require(requestKey);
        points.snapshot(userId);
        var previous = mall.previous(userId, key);
        if (previous != null) {
            if (previous.productId() != productId || previous.addressId() != addressId) throw new APIException("同一请求编号不能兑换不同商品");
            return RedemptionView.from(previous);
        }
        var product = mall.lock(productId);
        if (confirmation != null && (!product.name().equals(confirmation.name())
                || product.pointsCost() != confirmation.pointsCost())) {
            throw new APIException("QUOTE_CHANGED", "兑换商品或所需积分已变化，请重新确认");
        }
        String address = mall.address(userId, addressId);
        mall.takeStock(productId);
        points.consume(userId, product.pointsCost(), "MALL:" + userId + ":" + key, "兑换商品：" + product.name());
        mall.redeem(userId, product, addressId, key, address);
        return RedemptionView.from(mall.previous(userId, key));
    }
}
