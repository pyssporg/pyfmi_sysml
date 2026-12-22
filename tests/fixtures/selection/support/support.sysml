package SelectionSupport {
  private import PysspCore::*;

  attribute def IncludedMetadata :> FmuMetadata {
    attribute source = "prebuilt/Included.fmu";
    attribute implementation = "CoSimulation";
  }

  part def IncludedLeaf :> FmuModel {
    attribute fmu_meta : IncludedMetadata;
  }
}
