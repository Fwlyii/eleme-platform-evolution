package elm_bk;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.scheduling.annotation.ScheduledAnnotationBeanPostProcessor;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT, properties = {
        "app.scheduling.enabled=false",
        "app.monitoring.server.enabled=false",
        "jwt.secret=unit-test-only-secret-key-with-at-least-32-characters"
})
class ElmBkApplicationTests {

    @Autowired
    private ApplicationContext context;

    @Test
    void contextLoadsWithoutBackgroundSchedulersWhenDisabled() {
        assertEquals(0, context.getBeansOfType(ScheduledAnnotationBeanPostProcessor.class).size());
    }

}
