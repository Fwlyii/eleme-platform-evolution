package elm_bk.points.domain;

/** 入队时确定的发放结果，重试时不再依赖可变的营销规则。 */
public record PointsReward(int points, int validityDays, String description) {
    public static final PointsReward NONE = new PointsReward(0, 0, "");
}
