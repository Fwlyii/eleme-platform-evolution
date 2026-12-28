package elm_bk.wallet.service;

import elm_bk.mapper.BusinessMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Service;
import java.util.Objects;

@Service
@RequiredArgsConstructor
public class BusinessWalletAccess {
    private final BusinessMapper businesses;

    public void requireOwner(long businessId, long userId) {
        var business = businesses.selectBusinessById(businessId);
        if (business == null || !Objects.equals(business.getUserId(), userId)) {
            throw new AccessDeniedException("只能查看自己的商家钱包");
        }
    }
}
