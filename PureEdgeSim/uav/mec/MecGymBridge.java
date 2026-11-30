package uav.mec;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.File;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.PrintStream;
import java.io.UncheckedIOException;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** JSON-lines bridge (protocol "mec-v2-1") for offloading and optional periodic flight decisions.
 * Scheduler and admission stay fixed Java baselines. One decision = one step.
 *
 * in:  {"cmd":"reset","model_file":..,"model":{patch},"layout_seed":..,"task_seed":..,"scheduler":"EDF","admission":"NONE",
 *       "trace":false}   {"cmd":"save","path":DIR} (after an episode with trace=true)
 *      {"cmd":"step","action":0|1}  (0 = LOCAL, 1 = UAV)       {"cmd":"close"}
 *      For a STEERED model, reset with flight_control=true to receive decision_kind=flight observations.
 *      At these events the actions 0, 1 and 2 mean straight, left and right.
 * out: {"ready":true,...}  {"observation":[..],"done":false,"info":{..}}  {"observation":null,"done":true,"info":{metrics}}
 */
public final class MecGymBridge {
    public static final int FEATURES = 19;
    private final ObjectMapper json = new ObjectMapper();
    private final BufferedReader in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
    private final PrintStream out = System.out;
    private MecSimulator sim;

    private static final class Control extends RuntimeException {
        final JsonNode command;
        Control(JsonNode c) { super(null, null, false, false); command = c; }
    }

    /** Observation features, each roughly in [0,1]; clipped to [0,1]. Order is part of the protocol. */
    public static double[] features(Policies.OffloadView v, MecModel m) {
        var t = v.task();
        var f = v.forecast();
        double[] x = {
            t.estCycles() / 20, t.inputBytes() / 1.2e7, (t.deadline() - v.now()) / 90, t.priority() / 3.0,
            t.cls().equals(m.classes().get(0).name()) ? 1 : 0, m.classes().size() > 1 && t.cls().equals(m.classes().get(1).name()) ? 1 : 0,
            m.classes().size() > 2 && t.cls().equals(m.classes().get(2).name()) ? 1 : 0,
            v.local().estBacklogGc() / v.local().speedGcps() / 60, v.local().speedGcps(), v.local().tasks() / 20.0,
            v.uav().alive() ? 1 : 0, v.uav().estBacklogGc() / v.uav().speedGcps() / 60, v.uav().tasks() / 50.0,
            v.activeUplinks() / 20.0, v.distanceM() / 800,
            Math.min(1, (f.localFinish() - v.now()) / 90), Math.min(1, (f.uavFinish() - v.now()) / 90),
            f.localEnergyJ() / 100, f.uavEnergyJ() / 100,
        };
        for (int i = 0; i < x.length; i++) x[i] = Double.isFinite(x[i]) ? Math.max(0, Math.min(1, x[i])) : 1;
        return x;
    }

    private void send(Object o) {
        try { out.println(json.writeValueAsString(o)); out.flush(); }
        catch (IOException e) { throw new UncheckedIOException(e); }
    }

    private JsonNode read() {
        try {
            String line = in.readLine();
            return line == null ? json.readTree("{\"cmd\":\"close\"}") : json.readTree(line);
        } catch (IOException e) { throw new UncheckedIOException(e); }
    }

    private Map<String, Object> info(Policies.OffloadView v) {
        var p = sim.progress();
        var i = new LinkedHashMap<String, Object>();
        i.put("now", p.now()); i.put("arrived", p.arrived()); i.put("on_time", p.onTime());
        i.put("violated", p.violated()); i.put("marginal_j", p.marginalJ());
        if (v != null) {
            i.put("task_id", v.task().id()); i.put("class", v.task().cls());
            i.put("local_finish", v.forecast().localFinish()); i.put("uav_finish", v.forecast().uavFinish());
            i.put("deadline", v.task().deadline()); i.put("uav_alive", v.uav().alive());
            i.put("local_energy_j", v.forecast().localEnergyJ()); i.put("uav_energy_j", v.forecast().uavEnergyJ());
        }
        return i;
    }

    private Policies.Decision decide(Policies.OffloadView v, MecModel m) {
        var i = info(v);
        if (m.trajectory().steered()) i.put("decision_kind", "offload");
        return readAction(features(v, m), i, 2) == 1 ? Policies.Decision.UAV : Policies.Decision.LOCAL;
    }

    private MecSimulator.Turn steer(MecSimulator.FlightView v, MecModel m) {
        var i = info(null);
        i.put("decision_kind", "flight");
        i.put("x_m", v.x()); i.put("y_m", v.y()); i.put("heading_rad", v.headingRad());
        i.put("speed_mps", v.speedMps()); i.put("battery_fraction", v.batteryFraction());
        i.put("uav_queue", v.queueSize()); i.put("active_tasks", v.activeTasks());
        i.put("demand_x_m", v.demandX()); i.put("demand_y_m", v.demandY());
        double area = m.areaM();
        double[] x = new double[FEATURES];
        x[0] = v.x() / area;
        x[1] = v.y() / area;
        x[2] = (1 + Math.cos(v.headingRad())) / 2;
        x[3] = (1 + Math.sin(v.headingRad())) / 2;
        x[4] = v.batteryFraction();
        x[5] = Math.min(1, v.queueSize() / 50.0);
        x[6] = Math.min(1, v.activeTasks() / 100.0);
        x[7] = v.demandX() / area;
        x[8] = v.demandY() / area;
        x[9] = v.speedMps() / m.trajectory().speedMps();
        return MecSimulator.Turn.values()[readAction(x, i, 3)];
    }

    private int readAction(double[] features, Map<String, Object> info, int actions) {
        var obs = new LinkedHashMap<String, Object>();
        obs.put("observation", features); obs.put("done", false); obs.put("info", info);
        send(obs);
        while (true) {
            var c = read();
            String cmd = c.path("cmd").asText();
            if (cmd.equals("reset") || cmd.equals("close")) throw new Control(c);
            var action = c.path("action");
            if (cmd.equals("step") && action.isIntegralNumber() && action.canConvertToInt()
                    && action.asInt() >= 0 && action.asInt() < actions)
                return action.asInt();
            send(Map.of("error", "expected step with action in [0," + (actions - 1) + "], reset or close"));
        }
    }

    private void run() throws Exception {
        System.setOut(System.err); // keep any library output off the protocol stream
        send(Map.of("ready", true, "protocol", "mec-v2-1", "features", FEATURES));
        JsonNode c = read();
        while (!c.path("cmd").asText().equals("close")) {
            if (c.path("cmd").asText().equals("save")) { // full trace of the last finished episode (scripts/verify_mec.py)
                try {
                    if (sim == null || !sim.done()) throw new IllegalStateException("save needs a finished episode");
                    MecTrace.write(Path.of(c.get("path").asText()), sim.result());
                    send(Map.of("saved", true));
                } catch (Exception e) { send(Map.of("error", e.toString())); }
                c = read(); continue;
            }
            if (!c.path("cmd").asText().equals("reset")) { send(Map.of("error", "reset required")); c = read(); continue; }
            try {
                ObjectNode model = json.createObjectNode();
                if (c.has("model_file")) model = (ObjectNode) json.readTree(Path.of(c.get("model_file").asText()).toFile());
                if (c.has("model")) model = Json.merge(model, c.get("model"));
                MecModel m = MecModel.parse(model, Path.of("."));
                boolean joint = c.path("flight_control").asBoolean(false);
                if (joint && !m.trajectory().steered())
                    throw new IllegalArgumentException("flight_control requires a STEERED trajectory");
                long layout = c.path("layout_seed").asLong(0), seed = c.path("task_seed").asLong(0);
                var sc = Scenario.generate(m, layout, seed);
                var base = Policies.parse("ALL_LOCAL+" + c.path("scheduler").asText("EDF") + "+" + c.path("admission").asText("NONE"), 0);
                // "java_offload": run a Java baseline instead (reference for parity tests); no steps are requested.
                Policies.OffloadPolicy offload = c.has("java_offload")
                        ? Policies.offload(c.get("java_offload").asText(), MecRunner.policySeed(layout, seed)) : v -> decide(v, m);
                var policy = new Policies.Policy("PYTHON+" + c.path("scheduler").asText("EDF"), offload, base.scheduler(), base.admission());
                sim = new MecSimulator(sc, policy, c.path("trace").asBoolean(false),
                        joint ? v -> steer(v, m) : v -> MecSimulator.Turn.STRAIGHT);
                while (!sim.done()) sim.advanceTo(sim.nextEventTime());
                var done = new LinkedHashMap<String, Object>();
                done.put("observation", null); done.put("done", true);
                var i = new LinkedHashMap<String, Object>(info(null));
                i.put("metrics", MecMetrics.of(sim.result())); i.put("workload_sha256", sc.hash());
                i.put("model_version", m.version());
                double clusterSwitch = Scenario.clusterSwitchS(m, seed);
                if (Double.isFinite(clusterSwitch)) i.put("cluster_switch_s", clusterSwitch);
                done.put("info", i);
                send(done);
                c = read();
            } catch (Control control) {
                c = control.command;
            } catch (Exception e) {
                send(Map.of("error", e.toString()));
                c = read();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && args[0].equals("--classpath")) {
            var loader = MecGymBridge.class.getClassLoader();
            if (!(loader instanceof URLClassLoader urls))
                throw new IllegalStateException("Run --classpath via Maven exec:java");
            var paths = new ArrayList<String>();
            for (var url : urls.getURLs()) paths.add(Path.of(url.toURI()).toString());
            Files.createDirectories(Path.of("target"));
            Files.writeString(Path.of("target/drl-classpath.txt"), String.join(File.pathSeparator, paths));
            Path java = Path.of(System.getProperty("java.home"), "bin", "java.exe");
            if (!Files.isRegularFile(java)) java = java.resolveSibling("java");
            Files.writeString(Path.of("target/drl-java.txt"), java.toString());
            return;
        }
        if (args.length != 0) throw new IllegalArgumentException("no arguments");
        new MecGymBridge().run();
    }

    static List<String> featureNames() {
        return new ArrayList<>(List.of("est_cycles", "input_bytes", "slack", "priority", "class0", "class1", "class2",
                "local_backlog_s", "local_speed", "local_tasks", "uav_alive", "uav_backlog_s", "uav_tasks", "uplinks",
                "distance", "local_finish", "uav_finish", "local_energy", "uav_energy"));
    }
}
