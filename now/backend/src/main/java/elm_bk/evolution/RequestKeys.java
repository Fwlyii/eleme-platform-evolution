package elm_bk.evolution;

import elm_bk.exception.APIException;

public final class RequestKeys {
    private RequestKeys() {}

    public static String require(String key) {
        if (key == null || !key.matches("[A-Za-z0-9_-]{8,80}")) {
            throw new APIException("请求编号应为8至80位字母、数字、下划线或短横线");
        }
        return key;
    }
}
