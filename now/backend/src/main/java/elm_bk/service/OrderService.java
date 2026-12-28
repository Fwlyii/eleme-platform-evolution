package elm_bk.service;

import elm_bk.dto.OrderDTO;
import elm_bk.vo.OrderItemDetailVO;
import elm_bk.vo.OrderItemVO;
import elm_bk.vo.OrderVO;

import java.math.BigDecimal;
import java.util.List;

public interface OrderService {

    List<OrderVO> getCustomerOrderList(Long customerId);

    OrderVO getOrderById(Long orderId);

    OrderVO addOrder(OrderDTO orderDTO);




    List<OrderItemDetailVO> getOrderItemListByBusiness(Long businessId, Integer orderState);

    List<OrderItemVO> getOrderItemListByUser(Integer orderState);

    OrderItemDetailVO getOrderItemDetail(Long orderItemId);

    Long setOrderState(Long orderId, Integer orderState);

    Long setOrderState(Long orderId, Integer orderState, String paymentMethod, Integer pointsToUse);

    Long setOrderState(Long orderId, Integer orderState, String paymentMethod, Integer pointsToUse, Long couponId);

    Long setOrderState(Long orderId, Integer orderState, String paymentMethod, Integer pointsToUse,
                       Long couponId, BigDecimal expectedPayable);

    default Long orderSubmit(Long businessId, Long addressId) {
        return orderSubmit(businessId, addressId, null, "delivery");
    }

    Long orderSubmit(Long businessId, Long addressId, String idempotencyKey);

    default Long orderSubmit(Long businessId, Long addressId, String idempotencyKey, String serviceMode) {
        return orderSubmit(businessId, addressId, idempotencyKey, serviceMode, null);
    }

    /** 提交购物车中选中的商品；foodIds 为空时兼容旧行为。 */
    Long orderSubmit(Long businessId, Long addressId, String idempotencyKey,
                     String serviceMode, List<Long> foodIds);
}
