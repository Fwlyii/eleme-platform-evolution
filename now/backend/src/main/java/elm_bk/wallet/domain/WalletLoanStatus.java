package elm_bk.wallet.domain;

import elm_bk.exception.APIException;

public enum WalletLoanStatus {
    PENDING,
    OVERDUE,
    REPAID;

    public static WalletLoanStatus parseOptional(String code) {
        if (code == null || code.isBlank()) {
            return null;
        }
        try {
            return WalletLoanStatus.valueOf(code.trim().toUpperCase());
        } catch (IllegalArgumentException exception) {
            throw new APIException("不支持的借款状态: " + code);
        }
    }
}
