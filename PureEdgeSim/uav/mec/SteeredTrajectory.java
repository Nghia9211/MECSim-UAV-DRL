package uav.mec;

import java.util.ArrayList;
import java.util.List;

/** Piecewise straight motion with left/straight/right commands and a boundary hover fallback. */
final class SteeredTrajectory implements Trajectory {
    private final Spec spec;
    private final double area, altitude;
    private final List<MecSimulator.FlightLeg> legs = new ArrayList<>();

    SteeredTrajectory(Spec spec, double area, double altitude) {
        this.spec = spec;
        this.area = area;
        this.altitude = altitude;
    }

    double nextDecision() { return legs.size() * spec.decisionIntervalS(); }
    double heading() { return legs.isEmpty() ? 0 : legs.get(legs.size() - 1).heading(); }
    List<MecSimulator.FlightLeg> history() { return List.copyOf(legs); }

    void steer(double now, double end, MecSimulator.Turn turn) {
        double[] p = position(now);
        double offset = Math.toRadians(spec.turnDeg());
        double heading = heading() + switch (turn) {
            case LEFT -> offset;
            case STRAIGHT -> 0;
            case RIGHT -> -offset;
        };
        double speed = spec.speedMps();
        double x = p[0] + (end - now) * speed * Math.cos(heading);
        double y = p[1] + (end - now) * speed * Math.sin(heading);
        if (x < 0 || x > area || y < 0 || y > area) speed = 0;
        legs.add(new MecSimulator.FlightLeg(now, end, p[0], p[1], heading, speed, turn));
    }

    @Override public double speedMps() { return legs.isEmpty() ? 0 : legs.get(legs.size() - 1).speed(); }

    @Override public double[] position(double t) {
        if (legs.isEmpty()) return new double[]{area / 2, area / 2, altitude};
        int index = Math.min(legs.size() - 1, Math.max(0, (int) (t / spec.decisionIntervalS())));
        if (index > 0 && legs.get(index).start() > t) index--;
        if (index + 1 < legs.size() && legs.get(index + 1).start() <= t) index++;
        var leg = legs.get(index);
        double distance = leg.speed() * (Math.min(t, leg.end()) - leg.start());
        return new double[]{leg.x() + distance * Math.cos(leg.heading()),
                leg.y() + distance * Math.sin(leg.heading()), altitude};
    }
}
