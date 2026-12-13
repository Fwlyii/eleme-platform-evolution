package elm_bk.wallet.domain;

import elm_bk.exception.APIException;

public enum WalletOwnerType {
    USER,
    BUSINESS,
    PLATFORM;

    public static WalletOwnerType fromCode(String code) {
        if (code == null || code.isBlank()) {
            throw new APIException("无效的钱包归属类型");
        }
        try {
            return WalletOwnerType.valueOf(code.trim().toUpperCase());
        } catch (IllegalArgumentException exception) {
            throw new APIException("不支持的钱包归属类型: " + code);
        }
    }
}
