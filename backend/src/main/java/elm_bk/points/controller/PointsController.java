package elm_bk.points.controller;

import elm_bk.points.repository.PointsMallRepository;
import elm_bk.points.repository.PointsRepository;
import elm_bk.points.service.PointsEventService;
import elm_bk.points.service.PointsMallService;
import elm_bk.points.service.PointsService;
import elm_bk.result.HttpResult;
import elm_bk.service.CurrentUserService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Positive;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

@RestController
@RequestMapping("/api/v1/points")
@PreAuthorize("hasAuthority('USER')")
@RequiredArgsConstructor
public class PointsController {
    private final CurrentUserService current;
    private final PointsService points;
    private final PointsRepository rules;
    private final PointsMallRepository mall;
    private final PointsMallService redemptions;
    private final PointsEventService events;
    private final elm_bk.points.service.PointsQueryService queries;

    @GetMapping("/me")
    public HttpResult<PointsService.Snapshot> me() {
        return HttpResult.success(queries.snapshot(current.requireUserId()));
    }

    @GetMapping("/transactions")
    public HttpResult<?> history(@RequestParam(required=false) String kind, @RequestParam(required=false) String source,
                                  @RequestParam(defaultValue="30") int limit) {
        return HttpResult.success(points.history(current.requireUserId(), kind, source, limit));
    }

    @GetMapping("/rules")
    public HttpResult<?> rules() {
        return HttpResult.success(rules.rules().stream().filter(elm_bk.points.domain.PointsRule::enabled).toList());
    }

    @PostMapping("/check-in")
    public HttpResult<?> checkIn() {
        long userId = current.requireUserId();
        events.enqueue(userId, "ACTIVITY", "CHECKIN:" + userId + ":" + LocalDate.now(), BigDecimal.ZERO);
        return HttpResult.success();
    }

    @GetMapping("/products")
    public HttpResult<?> products() {
        return HttpResult.success(mall.products(false));
    }

    @PostMapping("/redemptions")
    public HttpResult<?> redeem(@Valid @RequestBody RedemptionRequest request) {
        return HttpResult.success(redemptions.redeem(current.requireUserId(), request.productId(), request.addressId(), request.requestKey()));
    }

    @GetMapping("/redemptions")
    public HttpResult<?> redemptions() {
        return HttpResult.success(mall.history(current.requireUserId()));
    }

    public record RedemptionRequest(@Positive long productId, @Positive long addressId, String requestKey) {}
}
