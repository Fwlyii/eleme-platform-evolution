package elm_bk.monitoring;

import jakarta.validation.constraints.*;
import java.util.List;

public record EmailAlertPolicy(boolean enabled,@NotEmpty @Size(max=10) List<@NotBlank @Email String> recipients,
                               @NotBlank @Email String from) {}
