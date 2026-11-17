package elm_bk.monitoring;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Component;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

@Component
@RequiredArgsConstructor
@ConditionalOnProperty(name="app.monitoring.server.enabled", havingValue="true", matchIfMissing=true)
public class SimpleHttpServer {
    private final MonitoringService monitoring;
    private final ObjectMapper json;
    @Value("${app.monitoring.server.host:127.0.0.1}")
    private String host;
    @Value("${app.monitoring.server.port:8888}")
    private int port;
    private HttpServer server;
    private ExecutorService executor;

    @PostConstruct
    public void start() throws IOException {
        byte[] page;
        try (var input = new ClassPathResource("monitoring/apistat.html").getInputStream()) {
            page = input.readAllBytes();
        }
        server = HttpServer.create(new InetSocketAddress(host, port), 32);
        executor = Executors.newFixedThreadPool(2, runnable -> {
            var thread = new Thread(runnable, "apistat-http");
            thread.setDaemon(true);
            return thread;
        });
        server.setExecutor(executor);
        server.createContext("/apistat", exchange -> {
            try {
                if (!"GET".equals(exchange.getRequestMethod())) {
                    respond(exchange, 405, "text/plain", "Method not allowed".getBytes(StandardCharsets.UTF_8));
                } else if ("/apistat/data".equals(exchange.getRequestURI().getPath())) {
                    respond(exchange, 200, "application/json", json.writeValueAsBytes(monitoring.dashboard()));
                } else if ("/apistat".equals(exchange.getRequestURI().getPath())) {
                    respond(exchange, 200, "text/html", page);
                } else {
                    respond(exchange, 404, "text/plain", new byte[0]);
                }
            } finally { exchange.close(); }
        });
        server.start();
    }

    public int port() { return server.getAddress().getPort(); }

    private void respond(HttpExchange exchange, int status, String type, byte[] body) throws IOException {
        exchange.getResponseHeaders().set("Content-Type", type + "; charset=utf-8");
        exchange.getResponseHeaders().set("Cache-Control", "no-store");
        exchange.getResponseHeaders().set("X-Content-Type-Options", "nosniff");
        exchange.sendResponseHeaders(status, body.length);
        exchange.getResponseBody().write(body);
    }

    @PreDestroy
    public void stop() {
        if (server != null) server.stop(0);
        if (executor != null) executor.shutdownNow();
    }
}
