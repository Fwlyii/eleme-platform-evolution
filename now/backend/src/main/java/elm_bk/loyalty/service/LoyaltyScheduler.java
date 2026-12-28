package elm_bk.loyalty.service;

import elm_bk.loyalty.repository.LoyaltyRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@RequiredArgsConstructor
@ConditionalOnProperty(name="app.points.worker.enabled",havingValue="true",matchIfMissing=true)
public class LoyaltyScheduler {
    private final LoyaltyRepository loyalty;
    private final MembershipService memberships;
    private final LoyaltyNotificationService notices;
    private long lastWarning;

    @Scheduled(initialDelay=15000,fixedDelay=60000)
    public void warnings() {
        long now=System.currentTimeMillis();
        if(now-lastWarning<notices.policy().intervalMinutes()*60000L)return;
        notices.warnExpiring();lastWarning=now;
    }

    @Scheduled(initialDelay=20000,fixedDelay=3600000)
    public void birthdays() {for(long userId:loyalty.birthdayUsers())memberships.claimBirthday(userId);}
}
