package Selection {
  private import ScalarValues::*;
  private import PysspCore::*;

  port def Signal {
    attribute value : Real;
  }

  attribute def GeneratedMetadata :> FmuMetadata {
    attribute source = "generated/Selected.fmu";
    attribute implementation = "CoSimulation";
  }

  attribute def AlternativeMetadata :> FmuMetadata {
    attribute source = "alternatives/Alternative.fmu";
    attribute implementation = "CoSimulation";
  }

  part def SelectedLeaf :> FmuModel {
    attribute fmu_meta : GeneratedMetadata;
    out port y : Signal;
  }

  part def AlternativeLeaf :> FmuModel {
    attribute fmu_meta : AlternativeMetadata;
    out port y : Signal;
  }

  variation part def LeafChoice {
    variant part selectedLeaf : SelectedLeaf;
    variant part alternativeLeaf : AlternativeLeaf;
  }

  part def Root :> SspModel {
    part leaf : LeafChoice;
  }
}
