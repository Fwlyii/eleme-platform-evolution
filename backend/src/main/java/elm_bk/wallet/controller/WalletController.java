package elm_bk.wallet.controller;

import elm_bk.exception.APIException;
import elm_bk.mapper.BusinessMapper;
import elm_bk.result.HttpResult;
import elm_bk.service.CurrentUserService;
import elm_bk.wallet.repository.WalletRepository;
import elm_bk.wallet.service.WalletService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

@RestController
@RequestMapping("/api/v1/wallet")
@RequiredArgsConstructor
public class WalletController {
    private final WalletService wallets;
    private final CurrentUserService current;
    private final BusinessMapper businesses;

    @GetMapping("/me")
    @PreAuthorize("hasAuthority('USER')")
    public HttpResult<WalletService.Snapshot> me() {
        return HttpResult.success(wallets.snapshot("USER", current.requireUserId()));
    }

    @GetMapping("/transactions")
    @PreAuthorize("hasAuthority('USER')")
    public HttpResult<List<WalletRepository.Transaction>> transactions(@RequestParam(defaultValue="30") int limit) {
        return HttpResult.success(wallets.history("USER", current.requireUserId(), limit));
    }

    @GetMapping("/loans")
    @PreAuthorize("hasAuthority('USER')")
    public HttpResult<?> loans(){return HttpResult.success(wallets.loans(current.requireUserId()));}

    @PostMapping("/recharge")
    @PreAuthorize("hasAuthority('USER')")
    public HttpResult<WalletService.Snapshot> recharge(@Valid @RequestBody MoneyRequest request) {
        return HttpResult.success(wallets.recharge(current.requireUserId(), request.amount(), request.requestKey()));
    }

    @PostMapping("/withdraw")
    @PreAuthorize("hasAuthority('USER')")
    public HttpResult<WalletService.Snapshot> withdraw(@Valid @RequestBody MoneyRequest request) {
        return HttpResult.success(wallets.withdraw("USER", current.requireUserId(), request.amount(), request.requestKey()));
    }

    @PostMapping("/repay")
    @PreAuthorize("hasAuthority('USER')")
    public HttpResult<WalletService.Snapshot> repay(@Valid @RequestBody MoneyRequest request) {
        return HttpResult.success(wallets.repay(current.requireUserId(), request.amount(), request.requestKey()));
    }

    @GetMapping("/business/{businessId}")
    @PreAuthorize("hasAuthority('BUSINESS')")
    public HttpResult<WalletService.Snapshot> business(@PathVariable long businessId) {
        requireOwner(businessId);
        return HttpResult.success(wallets.snapshot("BUSINESS", businessId));
    }

    @GetMapping("/business/{businessId}/transactions")
    @PreAuthorize("hasAuthority('BUSINESS')")
    public HttpResult<List<WalletRepository.Transaction>> businessHistory(@PathVariable long businessId) {
        requireOwner(businessId);
        return HttpResult.success(wallets.history("BUSINESS", businessId, 50));
    }

    @PostMapping("/business/{businessId}/withdraw")
    @PreAuthorize("hasAuthority('BUSINESS')")
    public HttpResult<WalletService.Snapshot> businessWithdraw(@PathVariable long businessId, @Valid @RequestBody MoneyRequest request) {
        requireOwner(businessId);
        return HttpResult.success(wallets.withdraw("BUSINESS", businessId, request.amount(), request.requestKey()));
    }

    private void requireOwner(long businessId) {
        var business = businesses.selectBusinessById(businessId);
        if (business == null || !Objects.equals(business.getUserId(), current.requireUserId())) {
            throw new org.springframework.security.access.AccessDeniedException("只能查看自己的商家钱包");
        }
    }

    public record MoneyRequest(@NotNull BigDecimal amount, String requestKey) {}
}
