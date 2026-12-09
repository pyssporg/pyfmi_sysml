#ifndef GENERATOR_GENERATOR_H
#define GENERATOR_GENERATOR_H

#include "Generator_InterfaceCommon.h"

/* Generated interface for Generator. Do not edit manually. */

#define GENERATOR_GENERATOR_GUID "{7f7f9f83-5b79-5d59-8c71-aae84f8de4ac}"

typedef enum Generator_Generator_ValueReference {
  GENERATOR_GENERATOR_VR_GAIN = 0,
  GENERATOR_GENERATOR_VR_OFFSET = 1,
  GENERATOR_GENERATOR_VR_Y_VALUE = 2,
} Generator_Generator_ValueReference;

enum { Generator_Generator_VrCount = 3 };

typedef struct Generator_Generator_VrInfo {
  unsigned int value_reference;
  Generator_DataType type;
  bool writable;
} Generator_Generator_VrInfo;

static const Generator_Generator_VrInfo Generator_Generator_VR_INFO[] = {
  {GENERATOR_GENERATOR_VR_GAIN, GENERATOR_DATA_REAL, true},
  {GENERATOR_GENERATOR_VR_OFFSET, GENERATOR_DATA_REAL, true},
  {GENERATOR_GENERATOR_VR_Y_VALUE, GENERATOR_DATA_REAL, false},
};
enum { Generator_Generator_VrInfoCount = 3 };

#ifdef __cplusplus
#include <string>

struct Generator_Generator_Instance {
  Generator_VrMapping vr_map[3] = {};
  double gain = 2.0;
  double offset = 0.5;
  Generator_RealSignal y = {};
  /* Implementer-owned state; the runtime never reads or writes it. */
  void* user_data = nullptr;
  void* runtime_context = nullptr;  /* Shell-owned; the runtime sets it, the model reads it. */
};

inline void Generator_Generator_initialize_vr_map(Generator_Generator_Instance* instance) {
  for (size_t i = 0; i < Generator_Generator_VrCount; ++i) {
    instance->vr_map[i] = {nullptr, GENERATOR_DATA_NONE, false};
  }
  instance->vr_map[GENERATOR_GENERATOR_VR_GAIN] = {&instance->gain, GENERATOR_DATA_REAL, true};
  instance->vr_map[GENERATOR_GENERATOR_VR_OFFSET] = {&instance->offset, GENERATOR_DATA_REAL, true};
  instance->vr_map[GENERATOR_GENERATOR_VR_Y_VALUE] = {&instance->y.value, GENERATOR_DATA_REAL, false};
}

#endif  /* __cplusplus */
#endif  /* GENERATOR_GENERATOR_H */