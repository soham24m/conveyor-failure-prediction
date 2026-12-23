# Physical AI and bearing life concepts

## Physics-informed approaches: three levels

1. **Physics-based features:** bearing defect frequencies (BPFO, BPFI, BSF,
   FTF) are computed from bearing geometry and shaft speed. Such features are
   already used in this project.
2. **Physics-based degradation model:** damage is assumed to grow monotonically
   and accelerate, in a Paris-law-like form, and is fitted to a health index to
   extrapolate remaining useful life. This physics-motivated model is added in
   Day 9.
3. **Physics-informed neural network (PINN):** a neural network is trained with
   a physics residual in its loss. This is **not implemented**; it is future
   work. The Day 9 model is not a PINN.

## Bearing life

The ISO 281 rated life is

\[
L_{10} = (C/P)^p \quad \text{million revolutions},
\]

where \(p=3\) for ball bearings and \(p=10/3\) for roller bearings. L10 is
the life that 90% of identical bearings reach or exceed. In hours,

\[
L_{10h} = L_{10} \times 10^6 / (60 \times rpm).
\]

Here \(C\) is dynamic load rating and \(P\) is equivalent load. The IMS
Rexnord ZA-2115 is a double-row roller bearing, so the default exponent is
10/3. Its rating is not specified here; obtain it from the manufacturer
datasheet before calculating a numerical L10.

L10 does not give life after a fault appears. Remaining life after defect
initiation depends on fault growth and must be estimated from the measured
degradation trend. The analysed record covers 967 valid snapshots at 10-minute
intervals and 2000 rpm, approximately 19.3 million revolutions. **Verify**
against the dataset readme whether the test ran beyond the rated life.

## Agent

An agent is a software unit that perceives its environment through inputs
(sensors), makes its own decisions toward a goal, and acts on those decisions.
For example, it can raise an alert, request more data, or trigger an
inspection. Standard properties are autonomy, reactivity, proactivity, and
social ability (Wooldridge and Jennings). A model or detector that only outputs
a score is not by itself an agent; it becomes one when it also decides what to
do with the result.

## Multi-agent system

A multi-agent system contains several agents that share an environment and
interact by communicating, coordinating, or negotiating to achieve a goal that
none could achieve alone. If the units never interact, the system is only
parallel models or an ensemble.

## When is a multi-agent system needed?

- It can be useful for different components with different physics, sensors,
  and failure modes (bearing, gearbox, motor), especially when one component's
  health affects others through cascading failure or throughput loss.
- Several copies of the same part do not by themselves require several agents.
  Four identical bearings with separate sensors can be handled by one model
  applied to each channel.
- A connection between agents is justified only by physical or functional
  coupling, such as a shared shaft, load or speed, vibration travelling between
  sensors, or a shared production line.

Whether the IMS bearings are coupled enough to justify a multi-agent system
was **not tested** in this project; it remains an open question.

The follow-up channel-agent prototype ranks the strongest active channel on
the available four-column run, but has no fault-source labels and does not
verify the columns' physical bearing mapping. Its leakage sweep is synthetic;
it tests a stated score-mixing assumption and is not a measurement of IMS
coupling.
