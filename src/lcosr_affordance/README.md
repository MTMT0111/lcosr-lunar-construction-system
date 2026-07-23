# lcosr_affordance

Construction affordance annotation for LCOS-R V2. The node subscribes to
`/lcosr/perception/object_evidence`, adds affordances from object type rules,
and publishes enriched evidence on `/lcosr/affordance/object_evidence`.

```bash
source ~/lcosr_ws/install/setup.bash
ros2 launch lcosr_affordance affordance.launch.py
ros2 topic echo /lcosr/affordance/object_evidence --once
```
