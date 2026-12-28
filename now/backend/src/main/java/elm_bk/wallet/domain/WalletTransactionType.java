package elm_bk.wallet.domain;

import elm_bk.exception.APIException;

public enum WalletTransactionType {
    RECHARGE,
    WITHDRAW,
    REPAY,
    PAYMENT,
    REFUND,
    MEMBERSHIP;

    public static WalletTransactionType parseOptional(String code) {
        if (code == null || code.isBlank()) {
            return null;
        }
        try {
            return WalletTransactionType.valueOf(code.trim().toUpperCase());
        } catch (IllegalArgumentException exception) {
            throw new APIException("不支持的交易类型: " + code);
        }
    }
}
