package elm_bk.loyalty.service;

import elm_bk.evolution.PolicyRepository;
import elm_bk.evolution.RequestKeys;
import elm_bk.exception.APIException;
import elm_bk.loyalty.domain.*;
import elm_bk.loyalty.repository.LoyaltyRepository;
import elm_bk.points.service.PointsService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.security.SecureRandom;
import java.time.*;
import java.util.List;

@Service
@RequiredArgsConstructor
public class MembershipService {
    private final LoyaltyRepository loyalty;
    private final PolicyRepository policies;
    private final PointsService points;
    private final SecureRandom random=new SecureRandom();

    public LoyaltyPolicy policy() {return policies.get("loyalty",LoyaltyPolicy.class,LoyaltyPolicy.defaults());}

    public Status status(long userId) {
        var profile=loyalty.profile(userId,false);
        var tier=policy().tier(profile.activeLevel());
        return new Status(profile.activeLevel(),tier,profile.expiresAt(),profile.birthday(),Math.max(0,tier.monthlyDraws()-loyalty.draws(userId,YearMonth.now())),policy());
    }

    @Transactional
    public void activate(long userId,MembershipLevel level) {
        loyalty.lock(userId);
        var profile=loyalty.profile(userId,true);
        if(level==MembershipLevel.NORMAL||level.ordinal()<profile.activeLevel().ordinal())throw new APIException("不能购买普通等级或降级会员");
        LocalDateTime now=LocalDateTime.now();
        LocalDateTime expires=profile.expiresAt()!=null&&profile.expiresAt().isAfter(now)?profile.expiresAt().plusDays(30):now.plusDays(30);
        loyalty.activate(userId,level,expires);
        if(loyalty.claim(userId,"MEMBERSHIP",level.name()))points.award(userId,policy().tier(level).signupPoints(),policy().rewardValidityDays(),"MEMBERSHIP","MEMBERSHIP:"+userId+":"+level,"会员等级奖励");
    }

    @Transactional
    public LoyaltyRepository.Draw draw(long userId,String requestKey) {
        String key=RequestKeys.require(requestKey);
        loyalty.lock(userId);
        var previous=loyalty.draw(userId,key);
        if(previous!=null)return previous;
        var status=status(userId);
        if(status.remainingDraws()<=0)throw new APIException("本月抽奖次数已用完，或尚未开通会员");
        var pool=policy().prizes().stream().filter(prize->prize.level()==status.level()).toList();
        int ticket=random.nextInt(10000);
        LoyaltyPolicy.Prize selected=null;
        for(var prize:pool){ticket-=prize.probabilityBps();if(ticket<0){selected=prize;break;}}
        if(selected==null)throw new IllegalStateException("会员奖池概率总和必须为10000");
        long available=points.snapshot(userId).available();
        int awarded=BigDecimal.valueOf(available).multiply(selected.multiplier().subtract(BigDecimal.ONE))
                .add(BigDecimal.valueOf(selected.points())).min(BigDecimal.valueOf(1000000)).setScale(0,RoundingMode.DOWN).intValueExact();
        points.award(userId,awarded,policy().lotteryValidityDays(),"LOTTERY","LOTTERY:"+userId+":"+key,selected.name());
        return loyalty.saveDraw(userId,key,status.level(),selected.name(),awarded);
    }

    @Transactional
    public void behavior(long userId,String source,String reference) {
        loyalty.lock(userId);
        if(!loyalty.claim(userId,source,reference))return;
        int reward=policy().tier(loyalty.profile(userId,true).activeLevel()).behaviorPoints();
        points.award(userId,reward,policy().rewardValidityDays(),source,source+":"+userId+":"+reference,"会员行为奖励："+source);
    }

    @Transactional
    public Status birthday(long userId,LocalDate birthday) {
        if(birthday==null||birthday.isAfter(LocalDate.now())||birthday.isBefore(LocalDate.now().minusYears(120)))throw new APIException("请输入有效生日");
        loyalty.lock(userId);
        var profile=loyalty.profile(userId,true);
        if(profile.birthday()!=null&&!profile.birthday().equals(birthday))throw new APIException("生日设置后不可重复修改");
        loyalty.birthday(userId,birthday);
        claimBirthday(userId);
        return status(userId);
    }

    @Transactional
    public void claimBirthday(long userId) {
        loyalty.lock(userId);
        var profile=loyalty.profile(userId,true);
        LocalDate today=LocalDate.now();
        if(profile.birthday()==null||!MonthDay.from(profile.birthday()).atYear(today.getYear()).equals(today))return;
        if(!loyalty.claim(userId,"BIRTHDAY",String.valueOf(today.getYear())))return;
        points.award(userId,policy().tier(profile.activeLevel()).birthdayPoints(),policy().rewardValidityDays(),"BIRTHDAY",
                "BIRTHDAY:"+userId+":"+today.getYear(),"生日积分奖励");
    }

    public void configure(LoyaltyPolicy policy) {
        if(policy.tiers().stream().map(LoyaltyPolicy.Tier::level).distinct().count()!=4)throw new APIException("必须配置四个不同会员等级");
        if(policy.tier(MembershipLevel.NORMAL).monthlyDraws()!=0||policy.tier(MembershipLevel.NORMAL).creditLimit().signum()!=0)throw new APIException("普通用户不能配置透支或会员抽奖次数");
        for(var level:List.of(MembershipLevel.SILVER,MembershipLevel.GOLD,MembershipLevel.DIAMOND)) {
            if(policy.prizes().stream().filter(prize->prize.level()==level).mapToInt(LoyaltyPolicy.Prize::probabilityBps).sum()!=10000)throw new APIException("每个会员奖池概率合计必须为10000");
            if(policy.tier(level).price().scale()>2)throw new APIException("会员价格最多两位小数");
        }
        policies.save("loyalty",policy);
    }

    public record Status(MembershipLevel level,LoyaltyPolicy.Tier tier,LocalDateTime expiresAt,LocalDate birthday,int remainingDraws,LoyaltyPolicy policy) {}
}
