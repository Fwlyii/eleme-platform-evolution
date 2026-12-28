"""通过真实顾客页面核对支付、接单前取消以及积分退回。"""
import json
from playwright.sync_api import expect


def capture_refund(page, frontend_base, capture, assets):
    page.set_default_timeout(10000)
    page.on("pageerror", lambda error: print("Page error", error))

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def change_status(name):
        with page.expect_response(lambda r: "/api/orders/status" in r.url and r.request.method == "PUT") as pending:
            button(name).click()
        response = pending.value.json()
        assert response["success"], response.get("message")

    page.goto(frontend_base + "/payment?orderId=101")
    expect(button("确认支付")).to_be_enabled()
    methods = page.locator("section.payment-methods")
    methods.locator(".wallet-brand").click()
    expect(methods.get_by_role("radio", name="钱包余额", exact=True)).to_be_checked()
    button("使用最多积分").click()
    expect(page.get_by_role("spinbutton", name="抵扣积分")).to_have_value("600")
    expect(methods.locator(".payment-quote strong")).to_have_text("¥24.00")
    expect(page.locator(".pay-total strong")).to_have_text("¥24.00")
    change_status("确认支付")
    page.wait_for_url("**/successfulPayment?orderId=101")
    page.goto(frontend_base + "/orderList")
    page.get_by_role("searchbox").fill("101")
    card = page.locator("article.order-card")
    expect(card).to_have_count(1)
    expect(button("取消订单")).to_be_visible()
    expect(card).to_contain_text("待商家接单")
    expect(card).to_contain_text("招牌鸡腿饭")
    capture("ui-refund-before.png", card, "订单 101 支付 24 元并抵扣 600 分，等待接单")
    button("取消订单").click()
    change_status("确认")
    expect(card).to_contain_text("已取消")
    expect(card.get_by_role("button", name="取消订单")).to_have_count(0)
    expect(page.get_by_text("订单取消成功", exact=True)).to_be_hidden()
    capture("ui-refund-after.png", card, "同一笔订单取消后列表刷新")
    with page.expect_response(lambda r: "/api/v1/points/me" in r.url) as points:
        page.goto(frontend_base + "/points")
    available = points.value.json()["data"]["available"]
    assert available == 600
    ledger = page.locator("section.points-history")
    expect(ledger.get_by_role("row").filter(has_text="订单退款")).to_contain_text("+600")
    expect(ledger.get_by_role("row").filter(has_text="订单支付积分抵扣")).to_contain_text("-600")
    capture("ui-refund-ledger.png", ledger.locator("table"), "取消后积分明细与退回记录")
    (assets / "evidence/refund-check.json").write_text(json.dumps({
        "order": 101, "environment": "H2", "payment": "wallet", "payable": 24,
        "spent": 600, "availableAfterRefund": available, "cancelled": True
    }, indent=2), encoding="utf-8")
