#ifndef SENSOR_TANK_H
#define SENSOR_TANK_H

#include "Sensor_InterfaceCommon.h"

/* Generated interface for Tank. Do not edit manually. */

#define SENSOR_TANK_GUID "{d3c51802-afb6-5981-9acf-6f165676a6da}"

typedef enum Sensor_Tank_ValueReference {
  SENSOR_TANK_VR_CAPACITY = 0,
  SENSOR_TANK_VR_RESERVE = 1,
  SENSOR_TANK_VR_SUPPLY_RATE = 2,
  SENSOR_TANK_VR_LEVEL_REMAINING = 3,
  SENSOR_TANK_VR_LEVEL_FRACTION = 4,
  SENSOR_TANK_VR_LEVEL_EMPTY = 5,
} Sensor_Tank_ValueReference;

enum { Sensor_Tank_VrCount = 6 };

typedef struct Sensor_Tank_VrInfo {
  unsigned int value_reference;
  Sensor_DataType type;
  bool writable;
} Sensor_Tank_VrInfo;

static const Sensor_Tank_VrInfo Sensor_Tank_VR_INFO[] = {
  {SENSOR_TANK_VR_CAPACITY, SENSOR_DATA_REAL, true},
  {SENSOR_TANK_VR_RESERVE, SENSOR_DATA_REAL, true},
  {SENSOR_TANK_VR_SUPPLY_RATE, SENSOR_DATA_REAL, true},
  {SENSOR_TANK_VR_LEVEL_REMAINING, SENSOR_DATA_REAL, false},
  {SENSOR_TANK_VR_LEVEL_FRACTION, SENSOR_DATA_REAL, false},
  {SENSOR_TANK_VR_LEVEL_EMPTY, SENSOR_DATA_BOOLEAN, false},
};
enum { Sensor_Tank_VrInfoCount = 6 };

#ifdef __cplusplus
#include <string>

struct Sensor_Tank_Instance {
  Sensor_VrMapping vr_map[6] = {};
  double capacity = 3160.0;
  double reserve = 0.08;
  Sensor_Rate supply = {};
  Sensor_LevelState level = {};
  /* Implementer-owned state; the runtime never reads or writes it. */
  void* user_data = nullptr;
  void* runtime_context = nullptr;  /* Shell-owned; the runtime sets it, the model reads it. */
};

inline void Sensor_Tank_initialize_vr_map(Sensor_Tank_Instance* instance) {
  for (size_t i = 0; i < Sensor_Tank_VrCount; ++i) {
    instance->vr_map[i] = {nullptr, SENSOR_DATA_NONE, false};
  }
  instance->vr_map[SENSOR_TANK_VR_CAPACITY] = {&instance->capacity, SENSOR_DATA_REAL, true};
  instance->vr_map[SENSOR_TANK_VR_RESERVE] = {&instance->reserve, SENSOR_DATA_REAL, true};
  instance->vr_map[SENSOR_TANK_VR_SUPPLY_RATE] = {&instance->supply.rate, SENSOR_DATA_REAL, true};
  instance->vr_map[SENSOR_TANK_VR_LEVEL_REMAINING] = {&instance->level.remaining, SENSOR_DATA_REAL, false};
  instance->vr_map[SENSOR_TANK_VR_LEVEL_FRACTION] = {&instance->level.fraction, SENSOR_DATA_REAL, false};
  instance->vr_map[SENSOR_TANK_VR_LEVEL_EMPTY] = {&instance->level.empty, SENSOR_DATA_BOOLEAN, false};
}

#endif  /* __cplusplus */
#endif  /* SENSOR_TANK_H */