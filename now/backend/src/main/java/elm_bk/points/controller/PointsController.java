package elm_bk.points.controller;

import com.fasterxml.jackson.databind.annotation.JsonDeserialize;
import elm_bk.evolution.ExactIntegerDeserializer;
import elm_bk.points.service.PointsQueryService;
import elm_bk.points.domain.PointsRule;
import elm_bk.points.service.PointsEventService;
import elm_bk.points.service.PointsMallService;
import elm_bk.points.service.PointsService;
import elm_bk.result.HttpResult;
import elm_bk.service.CurrentUserService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.NotBlank;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import elm_bk.points.domain.PointsPolicy;
import java.util.List;

@RestController
@RequestMapping("/api/v1/points")
@PreAuthorize("hasAuthority('USER')")
@RequiredArgsConstructor
public class PointsController {
    private final CurrentUserService current;
    private final PointsService points;
    private final PointsMallService redemptions;
    private final PointsEventService events;
    private final PointsQueryService queries;

    @GetMapping("/me")
    public HttpResult<AccountView> me() {
        var snapshot = queries.snapshot(current.requireUserId());
        var batches = snapshot.batches().stream()
                .map(b -> new BatchView(b.id(), b.userId(), b.remaining(), b.expiresAt(), b.source())).toList();
        var frozen = snapshot.frozenBatches().stream()
                .map(b -> new FrozenView(b.id(), b.amount(), b.source(), b.referenceKey(), b.expiresAt())).toList();
        return HttpResult.success(new AccountView(snapshot.available(), snapshot.expiringSoon(), batches,
                snapshot.policy(), snapshot.frozen(), snapshot.total(), frozen));
    }

    @GetMapping("/transactions")
    public HttpResult<List<OperationView>> history(@RequestParam(required = false) String kind,
                                                   @RequestParam(required = false) String source,
                                                   @RequestParam(required = false) Long beforeId,
                                                   @RequestParam(defaultValue = "30") int limit) {
        return HttpResult.success(points.history(current.requireUserId(), kind, source, beforeId, limit).stream()
                .map(row -> new OperationView(row.id(), row.kind(), row.pointsDelta(), row.description(), row.createdAt()))
                .toList());
    }

    @GetMapping("/transactions/page")
    public HttpResult<OperationPageView> historyPage(@RequestParam(required = false) String kind,
                                                     @RequestParam(required = false) String source,
                                                     @RequestParam(required = false) Long beforeId,
                                                     @RequestParam(defaultValue = "20") int limit) {
        var page = points.historyPage(current.requireUserId(), kind, source, beforeId, limit);
        var items = page.items().stream()
                .map(row -> new OperationView(row.id(), row.kind(), row.pointsDelta(), row.description(), row.createdAt()))
                .toList();
        return HttpResult.success(new OperationPageView(items, page.hasMore(), page.nextBeforeId()));
    }

    @GetMapping("/rules")
    public HttpResult<List<PointsRule>> rules() {
        return HttpResult.success(points.enabledRules());
    }

    @PostMapping("/check-in")
    public HttpResult<Void> checkIn() {
        long userId = current.requireUserId();
        events.enqueue(userId, "ACTIVITY", "CHECKIN:" + userId + ":" + LocalDate.now(), BigDecimal.ZERO);
        return HttpResult.success();
    }

    @GetMapping("/products")
    public HttpResult<List<PointsMallService.ProductView>> products() {
        return HttpResult.success(redemptions.products(false));
    }

    @PostMapping("/redemptions")
    public HttpResult<PointsMallService.RedemptionView> redeem(@Valid @RequestBody RedemptionRequest request) {
        var confirmation = new PointsMallService.ProductConfirmation(
                request.expectedProductName(), request.expectedPointsCost());
        return HttpResult.success(redemptions.redeem(current.requireUserId(), request.productId(),
                request.addressId(), request.requestKey(), confirmation));
    }

    @GetMapping("/redemptions")
    public HttpResult<List<PointsMallService.RedemptionView>> redemptions() {
        return HttpResult.success(redemptions.history(current.requireUserId()));
    }

    public record AccountView(long available, long expiringSoon, List<BatchView> batches, PointsPolicy policy,
                              long frozen, long total, List<FrozenView> frozenBatches) {}

    public record BatchView(long id, long userId, int remaining, LocalDateTime expiresAt, String source) {}

    public record FrozenView(long id, int amount, String source, String referenceKey, LocalDateTime expiresAt) {}

    public record OperationView(long id, String kind, int pointsDelta, String description, LocalDateTime createdAt) {}

    public record OperationPageView(List<OperationView> items, boolean hasMore, Long nextBeforeId) {}

    public record RedemptionRequest(@Positive long productId, @Positive long addressId, String requestKey,
                                    @NotBlank String expectedProductName,
                                    @JsonDeserialize(using = ExactIntegerDeserializer.class) @Positive int expectedPointsCost) {}
}
