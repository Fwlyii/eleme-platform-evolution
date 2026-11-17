package elm_bk.points.service;

import elm_bk.evolution.RequestKeys;
import elm_bk.exception.APIException;
import elm_bk.points.repository.PointsMallRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
public class PointsMallService {
    private final PointsMallRepository mall;
    private final PointsService points;

    @Transactional
    public PointsMallRepository.Redemption redeem(long userId, long productId, long addressId, String requestKey) {
        String key = RequestKeys.require(requestKey);
        points.snapshot(userId);
        var previous = mall.previous(userId, key);
        if (previous != null) {
            if (previous.productId() != productId || previous.addressId() != addressId) throw new APIException("同一请求编号不能兑换不同商品");
            return previous;
        }
        var product = mall.lock(productId);
        String address = mall.address(userId, addressId);
        mall.takeStock(productId);
        points.consume(userId, product.pointsCost(), "MALL:" + userId + ":" + key, "兑换商品：" + product.name());
        mall.redeem(userId, product, addressId, key, address);
        return mall.previous(userId, key);
    }
}
