package elm_bk.loyalty.controller;

import elm_bk.loyalty.domain.MembershipLevel;
import elm_bk.loyalty.repository.LoyaltyRepository;
import elm_bk.loyalty.service.*;
import elm_bk.result.HttpResult;
import elm_bk.service.CurrentUserService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import java.time.LocalDate;

@RestController
@RequestMapping("/api/v1/loyalty")
@RequiredArgsConstructor
@PreAuthorize("hasAuthority('USER')")
public class LoyaltyController {
    private final CurrentUserService current;
    private final MembershipService memberships;
    private final MembershipPurchaseService purchases;
    private final MarketingService marketing;
    private final LoyaltyRepository loyalty;

    @GetMapping("/membership")
    public HttpResult<?> membership(){return HttpResult.success(memberships.status(current.requireUserId()));}

    @PostMapping("/membership")
    public HttpResult<?> purchase(@Valid @RequestBody PurchaseRequest request){return HttpResult.success(purchases.purchase(current.requireUserId(),request.level(),request.requestKey()));}

    @PutMapping("/birthday")
    public HttpResult<?> birthday(@Valid @RequestBody BirthdayRequest request){return HttpResult.success(memberships.birthday(current.requireUserId(),request.birthday()));}

    @PostMapping("/birthday-reward")
    public HttpResult<?> birthdayReward(){memberships.claimBirthday(current.requireUserId());return HttpResult.success();}

    @PostMapping("/lottery/draw")
    public HttpResult<?> draw(@Valid @RequestBody DrawRequest request){return HttpResult.success(memberships.draw(current.requireUserId(),request.requestKey()));}

    @GetMapping("/lottery/records")
    public HttpResult<?> records(){return HttpResult.success(loyalty.draws(current.requireUserId()));}

    @GetMapping("/promotions")
    public HttpResult<?> promotions(){return HttpResult.success(marketing.activePromotions());}

    @GetMapping("/promotions/{id}/foods")
    public HttpResult<?> foods(@PathVariable long id){return HttpResult.success(loyalty.promotionFoods(marketing.requireActive(id).foodIds()));}

    public record PurchaseRequest(@NotNull MembershipLevel level,@NotBlank String requestKey) {}
    public record DrawRequest(@NotBlank String requestKey) {}
    public record BirthdayRequest(@NotNull @PastOrPresent LocalDate birthday) {}
}
