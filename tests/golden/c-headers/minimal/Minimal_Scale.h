#ifndef MINIMAL_SCALE_H
#define MINIMAL_SCALE_H

#include "Minimal_InterfaceCommon.h"

/* Generated interface for Scale. Do not edit manually. */

#define MINIMAL_SCALE_GUID "{f9f69d93-df75-5021-883a-efac00502b09}"

typedef enum Minimal_Scale_ValueReference {
  MINIMAL_SCALE_VR_GAIN = 0,
  MINIMAL_SCALE_VR_U_VALUE = 1,
  MINIMAL_SCALE_VR_Y_VALUE = 2,
} Minimal_Scale_ValueReference;

enum { Minimal_Scale_VrCount = 3 };

typedef struct Minimal_Scale_VrInfo {
  unsigned int value_reference;
  Minimal_DataType type;
  bool writable;
} Minimal_Scale_VrInfo;

static const Minimal_Scale_VrInfo Minimal_Scale_VR_INFO[] = {
  {MINIMAL_SCALE_VR_GAIN, MINIMAL_DATA_REAL, true},
  {MINIMAL_SCALE_VR_U_VALUE, MINIMAL_DATA_REAL, true},
  {MINIMAL_SCALE_VR_Y_VALUE, MINIMAL_DATA_REAL, false},
};
enum { Minimal_Scale_VrInfoCount = 3 };

#ifdef __cplusplus
#include <string>

struct Minimal_Scale_Instance {
  Minimal_VrMapping vr_map[3] = {};
  double gain = 2.0;
  Minimal_Signal u = {};
  Minimal_Signal y = {};
  /* Implementer-owned state; the runtime never reads or writes it. */
  void* user_data = nullptr;
  void* runtime_context = nullptr;  /* Shell-owned; the runtime sets it, the model reads it. */
};

inline void Minimal_Scale_initialize_vr_map(Minimal_Scale_Instance* instance) {
  for (size_t i = 0; i < Minimal_Scale_VrCount; ++i) {
    instance->vr_map[i] = {nullptr, MINIMAL_DATA_NONE, false};
  }
  instance->vr_map[MINIMAL_SCALE_VR_GAIN] = {&instance->gain, MINIMAL_DATA_REAL, true};
  instance->vr_map[MINIMAL_SCALE_VR_U_VALUE] = {&instance->u.value, MINIMAL_DATA_REAL, true};
  instance->vr_map[MINIMAL_SCALE_VR_Y_VALUE] = {&instance->y.value, MINIMAL_DATA_REAL, false};
}

#endif  /* __cplusplus */
#endif  /* MINIMAL_SCALE_H */