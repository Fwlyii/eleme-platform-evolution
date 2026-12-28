package elm_bk.evolution;

import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonDeserializer;

import java.io.IOException;

/** 天数、积分和库存等计数值必须为整数，避免 JSON 小数在参数校验前被截断。 */
public final class ExactIntegerDeserializer extends JsonDeserializer<Integer> {
    @Override
    public Integer deserialize(JsonParser parser, DeserializationContext context) throws IOException {
        if (parser.isExpectedNumberIntToken()) return parser.getIntValue();
        return context.reportInputMismatch(Integer.class, "请填写整数");
    }
}
