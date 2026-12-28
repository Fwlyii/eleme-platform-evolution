# 原版资产与订单流程

原版通过 `user_asset` 维护余额、积分和会员有效期。可在 [AssetServiceImpl](../backend/src/main/java/elm_bk/service/impl/AssetServiceImpl.java) 查看模拟充值、领券、开通会员和退款逻辑。

| 场景 | 对照版规则 |
| --- | --- |
| 模拟充值 | 仅在演示模式开放，单次 1 至 500 元，余额上限 2000 元 |
| 支付 | 先计算优惠券，再按 100 分抵 1 元抵扣，积分抵扣上限为用券后应付金额的 20% |
| 完成订单 | 实付金额按元向下取整后直接发放积分 |
| 取消订单 | 恢复库存、释放优惠券，并退回已扣除的积分和余额 |

[OrderSettlementService](../backend/src/main/java/elm_bk/service/OrderSettlementService.java) 在原项目中已负责结算。比较新版时，可先看这个类调用的服务及支付、退款、收货三个方法，再看对应的数据表变化。

新建数据库的表结构、种子数据与 003、005 迁移见[部署文档](DEPLOYMENT.md)。请为两版使用各自的演示环境。直接使用 MySQL 调试时，也应分库保存，避免新版迁移影响旧版对照。
