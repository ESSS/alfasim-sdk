import math
from collections.abc import Iterator, Mapping
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from typing import Any, Sequence, TypeAlias

import attr
import numpy as np
from attr.validators import in_, instance_of, optional
from barril.curve.curve import Curve
from barril.units import Array, Scalar
from typing_extensions import assert_never

from alfasim_sdk._internal import constants

from ..validators import non_empty_str
from .case_description_attributes import (
    ArrayDescriptionType,
    ArrayExpression,
    FloatDescriptionType,
    IntDescriptionType,
    InvalidReferenceError,
    Numpy1DArray,
    PhaseName,
    ScalarDescriptionType,
    ScalarExpression,
    attrib_array,
    attrib_curve,
    attrib_dict_of,
    attrib_enum,
    attrib_instance,
    attrib_instance_list,
    attrib_scalar,
    collapse_array_repr,
    dict_of,
    dict_of_array,
    dict_with_scalar,
    float_to_scalar,
    list_of_optional_integers,
    list_of_strings,
    numpy_array_validator,
)

# [[[cog
# # This cog has no output, it just declares and imports symbols used by cogs in this module.
#
# from alfasim_sdk._internal import constants
# from alfasim_sdk._internal.alfacase.case_description_attributes import generate_multi_input
# from alfasim_sdk._internal.alfacase.case_description_attributes import generate_multi_input_dict
#
# def cog_out_multi_input(prop_name, category, default_value, unit):
#   code = generate_multi_input(prop_name, category, default_value, unit)
#   cog.out(code)
#
# def cog_out_multi_input_dict(prop_name, category):
#   code = generate_multi_input_dict(prop_name, category)
#   cog.out(code)
#
# ]]]
# [[[end]]] (checksum: d41d8cd98f00b204e9800998ecf8427e)


@attr.s(frozen=True, slots=True, auto_attribs=True)
class PluginDescription:
    # The plugin id.
    name: str = attr.ib(validator=instance_of(str))
    # The current version of plugin.
    version: str | None = attr.ib(default=None, validator=optional(instance_of(str)))
    # The plugin input format depends on the specific plugin implementation.
    gui_models: dict[str, Any] = attr.ib(default=attr.Factory(dict))
    # A flag indicating if this plugin is enabled.
    is_enabled: bool = attr.ib(default=True)


@attr.s(frozen=True, slots=True, auto_attribs=True)
class PluginTracerReference:
    tracer_id: int


@attr.s(frozen=True, slots=True, auto_attribs=True)
class PluginInternalReference:
    plugin_item_id: int
    container_key: str | None = attr.ib(default=None)


@attr.s(frozen=True, slots=True, auto_attribs=True)
class PluginMultipleReference:
    container_key: str | None = attr.ib(default=None)
    item_id_list: list[int] = attr.ib(default=attr.Factory(list))


@attr.s(frozen=True, slots=True, auto_attribs=True)
class TracerReferencePluginTableColumn:
    """
    A column holding tracer references.

    :ivar tracer_ids:
        A list of tracer indexes (by declaration order in the tracer container), entries with
        the value `None` represent unset references.
    """

    tracer_ids: list[int | None] = attr.ib(validator=list_of_optional_integers)


@attr.s(frozen=True, slots=True, auto_attribs=True)
class InternalReferencePluginTableColumn:
    """
    A column holding internal references.

    :ivar plugin_item_ids:
        A list of item indexes (by declaration order in the relevant container), entries with
        the value `None` represent unset references.

    :ivar container_key:
        The name of a class defined in the plugin decorated with `container_model`.
    """

    plugin_item_ids: list[int | None] = attr.ib(validator=list_of_optional_integers)
    container_key: str = attr.ib(validator=non_empty_str)


@attr.s(frozen=True, slots=True, auto_attribs=True)
class PluginTableContainer:
    columns: dict[str, Any] = attr.ib(default=attr.Factory(dict))


@attr.s(frozen=True, slots=True, auto_attribs=True)
class PluginFileContent:
    path: Path = attr.ib(validator=instance_of(Path))
    content: bytes = attr.ib(validator=instance_of(bytes))
    size: int = attr.ib(validator=instance_of(int))
    modified_date: datetime = attr.ib(validator=instance_of(datetime))
    is_valid: bool = attr.ib(validator=instance_of(bool))

    @classmethod
    def from_path(
        cls, file_path: Path, root: Path | None = None
    ) -> "PluginFileContent":
        """
        Helper method for creation of ``FileContent`` from a ``Path`` object
        or a ``str`` with the absolute path.

        If ``root`` is not ``None`` the ``path`` attribute of the returned
        object will be relative to this folder if possible, ``file_path`` is
        used as is otherwise.
        """
        file_path = Path(file_path)
        rel_file_path = file_path
        if root is not None:
            with suppress(ValueError):
                rel_file_path = file_path.relative_to(root)

        if file_path.is_file():
            return cls(
                path=rel_file_path,
                content=file_path.read_bytes(),
                size=file_path.stat().st_size,
                modified_date=datetime.fromtimestamp(file_path.stat().st_mtime),
                is_valid=True,
            )
        else:
            return cls(
                path=rel_file_path,
                content=b"",
                size=0,
                modified_date=datetime.now(),
                is_valid=False,
            )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class SurgeVolumeOptionsDescription:
    """
    .. include:: /alfacase_definitions/SurgeVolumeOptionsDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_time.txt
    .. include:: /alfacase_definitions/list_of_unit_for_volume_flow_rate.txt
    """

    time_mode: constants.SurgeVolumeTimeMode = attrib_enum(
        type_=constants.SurgeVolumeTimeMode,
        default=constants.SurgeVolumeTimeMode.AllSimulation,
    )
    drainage_mode: constants.DrainageRateMode = attrib_enum(
        type_=constants.DrainageRateMode, default=constants.DrainageRateMode.Automatic
    )
    start_time: ScalarDescriptionType | None = attrib_scalar(
        category="time", is_optional=True, default=None
    )
    end_time: ScalarDescriptionType | None = attrib_scalar(
        category="time", is_optional=True, default=None
    )
    maximum_drainage_rate: ScalarDescriptionType | None = attrib_scalar(
        category="volume flow rate", is_optional=True, default=None
    )


@attr.s(kw_only=True, auto_attribs=True)
class _BaseTrendOutputDescription:
    name: str | None = attr.ib(default=None, validator=optional(instance_of(str)))
    curve_names: list[str] = attr.ib(validator=list_of_strings)


@attr.s(auto_attribs=True, kw_only=True)
class PositionalPipeTrendDescription(_BaseTrendOutputDescription):
    """
    .. include:: /alfacase_definitions/PositionalPipeTrendDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    """

    location: constants.OutputAttachmentLocation = attrib_enum(
        type_=constants.OutputAttachmentLocation
    )
    position: Scalar = attrib_scalar(category="length")
    element_name: str | None = attr.ib(
        validator=optional(instance_of(str)), default=None
    )
    surge_volume_options: SurgeVolumeOptionsDescription = attrib_instance(
        SurgeVolumeOptionsDescription
    )


@attr.s(auto_attribs=True)
class GlobalTrendDescription(_BaseTrendOutputDescription):
    """
    .. include:: /alfacase_definitions/GlobalTrendDescription.txt
    """


@attr.s(auto_attribs=True, kw_only=True)
class OverallPipeTrendDescription(_BaseTrendOutputDescription):
    """
    .. include:: /alfacase_definitions/OverallPipeTrendDescription.txt
    """

    location: constants.OutputAttachmentLocation = attrib_enum(
        type_=constants.OutputAttachmentLocation
    )
    element_name: str | None = attr.ib(
        validator=optional(instance_of(str)), default=None
    )


@attr.s(auto_attribs=True)
class EquipmentTrendDescription(_BaseTrendOutputDescription):
    """
    .. include:: /alfacase_definitions/EquipmentTrendDescription.txt
    """

    element_name: str | None = attr.ib(
        validator=optional(instance_of(str)), default=None
    )


@attr.s(auto_attribs=True)
class SeparatorTrendDescription(_BaseTrendOutputDescription):
    """
    .. include:: /alfacase_definitions/SeparatorTrendDescription.txt
    """

    element_name: str | None = attr.ib(
        validator=optional(instance_of(str)), default=None
    )


@attr.s(auto_attribs=True)
class ControllerTrendDescription(_BaseTrendOutputDescription):
    """
    .. include:: /alfacase_definitions/ControllerTrendDescription.txt
    """

    element_name: str | None = attr.ib(
        validator=optional(instance_of(str)), default=None
    )


@attr.s(auto_attribs=True)
class ProfileOutputDescription:
    """
    .. include:: /alfacase_definitions/ProfileOutputDescription.txt
    """

    curve_names: list[str] = attr.ib(validator=list_of_strings)
    location: constants.OutputAttachmentLocation = attrib_enum(
        type_=constants.OutputAttachmentLocation
    )
    element_name: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )


@attr.s(auto_attribs=True)
class TrendsOutputDescription:
    """
    .. include:: /alfacase_definitions/TrendsOutputDescription.txt
    """

    positional_pipe_trends: list[PositionalPipeTrendDescription] = attrib_instance_list(
        PositionalPipeTrendDescription
    )
    overall_pipe_trends: list[OverallPipeTrendDescription] = attrib_instance_list(
        OverallPipeTrendDescription
    )
    global_trends: list[GlobalTrendDescription] = attrib_instance_list(
        GlobalTrendDescription
    )
    equipment_trends: list[EquipmentTrendDescription] = attrib_instance_list(
        EquipmentTrendDescription
    )
    separator_trends: list[SeparatorTrendDescription] = attrib_instance_list(
        SeparatorTrendDescription
    )
    controller_trends: list[ControllerTrendDescription] = attrib_instance_list(
        ControllerTrendDescription
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class CaseOutputDescription:
    """
    .. include:: /alfacase_definitions/CaseOutputDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_time.txt
    """

    automatic_trend_frequency: bool = attr.ib(default=True, validator=instance_of(bool))
    trends: TrendsOutputDescription = attrib_instance(TrendsOutputDescription)
    trend_frequency: ScalarDescriptionType = attrib_scalar(default=Scalar(0.1, "s"))
    automatic_profile_frequency: bool = attr.ib(
        default=True, validator=instance_of(bool)
    )
    profiles: list[ProfileOutputDescription] = attrib_instance_list(
        ProfileOutputDescription
    )
    profile_frequency: ScalarDescriptionType = attrib_scalar(default=Scalar(0.1, "s"))


@attr.s(kw_only=True, auto_attribs=True)
class _MassSourceCommon:
    """
    :ivar total_mass_flow_rate:
        Used when source_type == constants.MassSourceType.TotalMassFlowRatePvtSplit

    :ivar mass_flow_rates:
        Used when source_type == constants.MassSourceType.MassFlowRates

    :ivar gas_oil_ratio:
        Used when source_type is one of:
            - constants.MassSourceType.FlowRateGasGorWc
            - constants.MassSourceType.FlowRateOilGorWc
            - constants.MassSourceType.FlowRateWaterGorWc

    :ivar volumetric_flow_rates_std:
        Used when source_type is one of:
            - AllVolumetricFlowRates                        (All phases are filled)
            - constants.MassSourceType.FlowRateGasGorWc     (Only the Gas phase if filled)
            - constants.MassSourceType.FlowRateOilGorWc     (Only the Oil phase if filled)
            - constants.MassSourceType.FlowRateWaterGorWc   (Only the Water phase if filled)

    :ivar water_cut:
        Used when the Hydrodynamic model has Water phase and source_type is one of:
            - constants.MassSourceType.FlowRateGasGorWc
            - constants.MassSourceType.FlowRateOilGorWc
            - constants.MassSourceType.FlowRateWaterGorWc
            - constants.MassSourceType.FlowRateLiquidGlrWc

    :ivar liquid_volumetric_flow_rate_std:
        Used when source_type == constants.MassSourceType.FlowRateLiquidGlrWc

    :ivar gas_liquid_ratio:
        Used when source_type == constants.MassSourceType.FlowRateLiquidGlrWc

    .. include:: /alfacase_definitions/list_of_unit_for_temperature.txt
    .. include:: /alfacase_definitions/list_of_unit_for_volume_flow_rate.txt
    .. include:: /alfacase_definitions/list_of_unit_for_mass_flow_rate.txt
    .. include:: /alfacase_definitions/list_of_unit_for_volume_fraction.txt
    .. include:: /alfacase_definitions/list_of_unit_for_standard_volume_per_standard_volume.txt
    """

    fluid: str | None = attr.ib(default=None, validator=optional(instance_of(str)))
    tracer_mass_fraction: ArrayDescriptionType = attr.ib(
        default=Array([], "-"),
        validator=instance_of(ArrayDescriptionType),
        metadata={"type": "array", "category": "mass fraction"},
    )

    # [[[cog
    # cog_out_multi_input("temperature", "temperature", constants.DEFAULT_TEMPERATURE_IN_K, "K")
    # ]]]
    # fmt: off
    temperature_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    temperature: ScalarDescriptionType = attrib_scalar(
        default=Scalar('temperature', 288.6, 'K')
    )
    temperature_curve: Curve = attrib_curve(
        default=Curve(Array('temperature', [], 'K'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: 707ae01f2d59528c4595e8e25f916295)

    source_type: constants.MassSourceType = attrib_enum(
        default=constants.MassSourceType.MassFlowRates
    )

    # [[[cog
    # cog_out_multi_input_dict("volumetric_flow_rates_std", "standard volume per time")
    # ]]]
    # fmt: off
    volumetric_flow_rates_std_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    volumetric_flow_rates_std: dict[str, ScalarDescriptionType] = attr.ib(
        default=attr.Factory(dict), validator=dict_of((Scalar, ScalarExpression)),
        metadata={"type": "scalar_dict", "category": 'standard volume per time'},
    )
    volumetric_flow_rates_std_curve: dict[str, Curve] = attr.ib(
        default=attr.Factory(dict), validator=dict_of(Curve),
        metadata={"type": "curve_dict", "category": 'standard volume per time'},
    )
    # fmt: on
    # [[[end]]] (checksum: af23ef96c05f0007612cd41c6cf738d7)

    # [[[cog
    # cog_out_multi_input_dict("mass_flow_rates", "mass flow rate")
    # ]]]
    # fmt: off
    mass_flow_rates_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    mass_flow_rates: dict[str, ScalarDescriptionType] = attr.ib(
        default=attr.Factory(dict), validator=dict_of((Scalar, ScalarExpression)),
        metadata={"type": "scalar_dict", "category": 'mass flow rate'},
    )
    mass_flow_rates_curve: dict[str, Curve] = attr.ib(
        default=attr.Factory(dict), validator=dict_of(Curve),
        metadata={"type": "curve_dict", "category": 'mass flow rate'},
    )
    # fmt: on
    # [[[end]]] (checksum: 4e1fdd8fa9aa5cf3ae6b10f3050f69c1)

    # [[[cog
    # cog_out_multi_input("total_mass_flow_rate", "mass flow rate", 1.0, "kg/s")
    # ]]]
    # fmt: off
    total_mass_flow_rate_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    total_mass_flow_rate: ScalarDescriptionType = attrib_scalar(
        default=Scalar('mass flow rate', 1.0, 'kg/s')
    )
    total_mass_flow_rate_curve: Curve = attrib_curve(
        default=Curve(Array('mass flow rate', [], 'kg/s'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: 6dd3e49453d6a173bdc8b7bebd2bbc38)

    # [[[cog
    # cog_out_multi_input("water_cut", "volume fraction", 0.0, "-")
    # ]]]
    # fmt: off
    water_cut_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    water_cut: ScalarDescriptionType = attrib_scalar(
        default=Scalar('volume fraction', 0.0, '-')
    )
    water_cut_curve: Curve = attrib_curve(
        default=Curve(Array('volume fraction', [], '-'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: 53609e0b45bf46a5aaf61afaf695d4ea)

    # [[[cog
    # cog_out_multi_input("gas_oil_ratio", "standard volume per standard volume", 0.0, "sm3/sm3")
    # ]]]
    # fmt: off
    gas_oil_ratio_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    gas_oil_ratio: ScalarDescriptionType = attrib_scalar(
        default=Scalar('standard volume per standard volume', 0.0, 'sm3/sm3')
    )
    gas_oil_ratio_curve: Curve = attrib_curve(
        default=Curve(Array('standard volume per standard volume', [], 'sm3/sm3'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: 437a943db2f8976e463c22301c8e0f4b)

    # [[[cog
    # cog_out_multi_input("liquid_volumetric_flow_rate_std", "standard volume per time", 0.0, "sm3/d")
    # ]]]
    # fmt: off
    liquid_volumetric_flow_rate_std_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    liquid_volumetric_flow_rate_std: ScalarDescriptionType = attrib_scalar(
        default=Scalar('standard volume per time', 0.0, 'sm3/d')
    )
    liquid_volumetric_flow_rate_std_curve: Curve = attrib_curve(
        default=Curve(Array('standard volume per time', [], 'sm3/d'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: 5517f9f8eed4e30c601869581cf10a0c)

    # [[[cog
    # cog_out_multi_input("gas_liquid_ratio", "standard volume per standard volume", 0.0, "sm3/sm3")
    # ]]]
    # fmt: off
    gas_liquid_ratio_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    gas_liquid_ratio: ScalarDescriptionType = attrib_scalar(
        default=Scalar('standard volume per standard volume', 0.0, 'sm3/sm3')
    )
    gas_liquid_ratio_curve: Curve = attrib_curve(
        default=Curve(Array('standard volume per standard volume', [], 'sm3/sm3'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: ef3ee0d56ef9098755c542250aa956cb)


@attr.s(kw_only=True, auto_attribs=True)
class _PressureSourceCommon:
    """

    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    .. include:: /alfacase_definitions/list_of_unit_for_temperature.txt
    .. include:: /alfacase_definitions/list_of_unit_for_mass_fraction.txt
    .. include:: /alfacase_definitions/list_of_unit_for_volume_fraction.txt
    .. include:: /alfacase_definitions/list_of_unit_for_standard_volume_per_standard_volume.txt
    """

    # [[[cog
    # cog_out_multi_input("pressure", "pressure", 1.0e5, "Pa")
    # ]]]
    # fmt: off
    pressure_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    pressure: ScalarDescriptionType = attrib_scalar(
        default=Scalar('pressure', 100000.0, 'Pa')
    )
    pressure_curve: Curve = attrib_curve(
        default=Curve(Array('pressure', [], 'Pa'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: 3604863b092d15ef9ecbb62fede69c77)

    # [[[cog
    # cog_out_multi_input("temperature", "temperature", constants.DEFAULT_TEMPERATURE_IN_K, "K")
    # ]]]
    # fmt: off
    temperature_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    temperature: ScalarDescriptionType = attrib_scalar(
        default=Scalar('temperature', 288.6, 'K')
    )
    temperature_curve: Curve = attrib_curve(
        default=Curve(Array('temperature', [], 'K'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: 707ae01f2d59528c4595e8e25f916295)

    fluid: str | None = attr.ib(default=None, validator=optional(instance_of(str)))

    tracer_mass_fraction: ArrayDescriptionType = attr.ib(
        default=Array([], "-", "mass fraction"),
        validator=instance_of(ArrayDescriptionType),
        metadata={"type": "array", "category": "mass fraction"},
    )

    split_type: constants.MassInflowSplitType = attrib_enum(
        default=constants.MassInflowSplitType.ConstantVolumeFraction
    )

    # [[[cog
    # cog_out_multi_input_dict("mass_fractions", "mass fraction")
    # ]]]
    # fmt: off
    mass_fractions_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    mass_fractions: dict[str, ScalarDescriptionType] = attr.ib(
        default=attr.Factory(dict), validator=dict_of((Scalar, ScalarExpression)),
        metadata={"type": "scalar_dict", "category": 'mass fraction'},
    )
    mass_fractions_curve: dict[str, Curve] = attr.ib(
        default=attr.Factory(dict), validator=dict_of(Curve),
        metadata={"type": "curve_dict", "category": 'mass fraction'},
    )
    # fmt: on
    # [[[end]]] (checksum: c61e171c35e80169c1fd903803ad4d96)

    # [[[cog
    # cog_out_multi_input_dict("volume_fractions", "volume fraction")
    # ]]]
    # fmt: off
    volume_fractions_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    volume_fractions: dict[str, ScalarDescriptionType] = attr.ib(
        default=attr.Factory(dict), validator=dict_of((Scalar, ScalarExpression)),
        metadata={"type": "scalar_dict", "category": 'volume fraction'},
    )
    volume_fractions_curve: dict[str, Curve] = attr.ib(
        default=attr.Factory(dict), validator=dict_of(Curve),
        metadata={"type": "curve_dict", "category": 'volume fraction'},
    )
    # fmt: on
    # [[[end]]] (checksum: 628590a46be39251974265f755662d3f)

    # [[[cog
    # cog_out_multi_input("gas_liquid_ratio", "standard volume per standard volume", 0.0, "sm3/sm3")
    # ]]]
    # fmt: off
    gas_liquid_ratio_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    gas_liquid_ratio: ScalarDescriptionType = attrib_scalar(
        default=Scalar('standard volume per standard volume', 0.0, 'sm3/sm3')
    )
    gas_liquid_ratio_curve: Curve = attrib_curve(
        default=Curve(Array('standard volume per standard volume', [], 'sm3/sm3'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: ef3ee0d56ef9098755c542250aa956cb)

    # [[[cog
    # cog_out_multi_input("gas_oil_ratio", "standard volume per standard volume", 0.0, "sm3/sm3")
    # ]]]
    # fmt: off
    gas_oil_ratio_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    gas_oil_ratio: ScalarDescriptionType = attrib_scalar(
        default=Scalar('standard volume per standard volume', 0.0, 'sm3/sm3')
    )
    gas_oil_ratio_curve: Curve = attrib_curve(
        default=Curve(Array('standard volume per standard volume', [], 'sm3/sm3'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: 437a943db2f8976e463c22301c8e0f4b)

    # [[[cog
    # cog_out_multi_input("water_cut", "volume fraction", 0.0, "-")
    # ]]]
    # fmt: off
    water_cut_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    water_cut: ScalarDescriptionType = attrib_scalar(
        default=Scalar('volume fraction', 0.0, '-')
    )
    water_cut_curve: Curve = attrib_curve(
        default=Curve(Array('volume fraction', [], '-'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: 53609e0b45bf46a5aaf61afaf695d4ea)


@attr.s(frozen=True, slots=True, auto_attribs=True)
class CompositionDescription:
    """
    :ivar component:
        Name of the component available created on:
            PvtModelCompositionalDescription.light_components
            PvtModelCompositionalDescription.heavy_components

        .. note:: CompositionDescription can only refer to components created from the same PvtModelCompositionalDescription

    .. include:: /alfacase_definitions/CompositionDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_mole_per_mole.txt
    .. include:: /alfacase_definitions/list_of_unit_for_molar_thermodynamic_energy.txt

    """

    component: str | None = attr.ib(validator=optional(instance_of(str)), default=None)
    molar_fraction: ScalarDescriptionType = attrib_scalar(default=Scalar(0, "mol/mol"))
    reference_enthalpy: ScalarDescriptionType = attrib_scalar(
        default=Scalar(0, "J/mol")
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class BipDescription:
    """
    .. include:: /alfacase_definitions/BipDescription.txt
    """

    component_1: str = attr.ib(validator=instance_of(str))
    component_2: str = attr.ib(validator=instance_of(str))
    value: FloatDescriptionType = attr.ib(validator=instance_of(FloatDescriptionType))


@attr.s(frozen=True, slots=True, auto_attribs=True)
class CompositionalFluidDescription:
    """
    .. include:: /alfacase_definitions/CompositionalFluidDescription.txt
    """

    composition: list[CompositionDescription] = attrib_instance_list(
        CompositionDescription
    )
    fraction_pairs: list[BipDescription] = attrib_instance_list(BipDescription)


@attr.s(frozen=True, slots=True, auto_attribs=True)
class CombinedFluidDescription:
    """
    .. include:: /alfacase_definitions/CombinedFluidDescription.txt
    """

    pvt_model: str | None = attr.ib(default=None, validator=optional(instance_of(str)))


@attr.s(slots=True, kw_only=True, auto_attribs=True)
class MassSourceEquipmentDescription(_MassSourceCommon):
    """
    .. include:: /alfacase_definitions/MassSourceEquipmentDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    """

    position: ScalarDescriptionType = attrib_scalar(category="length")


@attr.s(frozen=True, slots=True, kw_only=True, auto_attribs=True)
class SpeedCurveDescription:
    """
    .. include:: /alfacase_definitions/SpeedCurveDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_angle_per_time.txt

    """

    time: ArrayDescriptionType = attrib_array(Array([0], "s"))
    speed: ArrayDescriptionType = attrib_array(
        Array([500], "rpm"), category="angle per time"
    )


# fmt: off
@attr.s(frozen=True, slots=True, kw_only=True,auto_attribs=True)
class TablePumpDescription:
    """

    :ivar speeds:
        Pump rotational speed values

    :ivar void_fractions:
        Pump void fraction values

    :ivar flow_rates:
        Pump flow rate values

    :ivar pressure_boosts:
        Pump pressure boost values

    :ivar heads:
        Pump head values. Using SI units,
        H [m] = P [Pa] * Q [m^3/s] / rho_ref [kg/m^3] / g [m/s^2]
        rho_ref = 1000.0 [kg/m^3]
        g = 9.81 [m/s^2]

    :ivar efficiencies:
        Pump efficiency values

    :ivar powers:
        Pump power values. There a relation between other pump variables and power. In SI units:
        BHP [W] = P [Pa] * Q [m^3/s] / eff [%]

    :ivar torques:
        Pump torque values. Used for PCP pumps.

    .. include:: /alfacase_definitions/TablePumpDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_angle_per_time.txt
    .. include:: /alfacase_definitions/list_of_unit_for_volume_flow_rate.txt
    .. include:: /alfacase_definitions/list_of_unit_for_volume_fraction.txt
    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    .. include:: /alfacase_definitions/list_of_unit_for_torque.txt
    """
    speeds: ArrayDescriptionType = attrib_array(Array("angle per time", [0.0] * 12 + [400.0] * 12 + [600.0] * 12, 'rpm'))
    void_fractions: ArrayDescriptionType = attrib_array(Array("volume fraction", ([0.0] * 6 + [0.1] * 6) * 3, '-'))
    flow_rates: ArrayDescriptionType = attrib_array(Array([0.0, 0.05, 0.1, 0.15, 0.2, 0.3] * 6, 'm3/s'))

    pressure_boosts: ArrayDescriptionType = attrib_array(Array(
            [0.0] * 12
            +[
                12.0, 10.0, 9.0, 7.5, 5.0, 0.0, 10.0, 9.0, 8.0, 6.0, 3.5, 0.0,
                14.0, 12.0, 10.0, 8.0, 5.5, 0.0, 13.5, 11.2, 9.5, 7.6, 5.2, 0.0,
            ],
            'bar',
        )
    )


    heads: ArrayDescriptionType = attrib_array(Array(
        [0.0] * 12
        + [
            12.0, 10.0, 9.0, 7.5, 5.0, 0.0, 10.0, 9.0, 8.0, 6.0, 3.5, 0.0,
            14.0, 12.0, 10.0, 8.0, 5.5, 0.0, 13.5, 11.2, 9.5, 7.6, 5.2, 0.0,
        ],
        'm',
    ) * 1.0e5 / (1000.0 * 9.81)
                         )

    efficiencies: ArrayDescriptionType = attrib_array(Array(
        [0.000, 0.311, 0.511, 0.600, 0.578, 0.200, 0.000, 0.280, 0.460, 0.540, 0.520, 0.180] +
        [0.000, 0.311, 0.511, 0.600, 0.578, 0.200, 0.000, 0.280, 0.460, 0.540, 0.520, 0.180] +
        [0.000, 0.311, 0.511, 0.600, 0.578, 0.200, 0.000, 0.280, 0.460, 0.540, 0.520, 0.180],
        '%',
         )
          )


    powers: ArrayDescriptionType = attrib_array(Array(
        [0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00] +
        [160714.29, 160714.29, 176086.96, 187500.00, 173076.92, 0.00, 160714.29, 160714.29, 173913.04, 166666.67,
        134615.38, 0.00] +
        [192857.14, 192857.14, 195652.17, 200000.00, 190384.62, 0.00, 200000.00, 200000.00, 206521.74, 211111.11,
        200000.00, 0.00],
        'W',
        )
    )

    torques: ArrayDescriptionType = attrib_array(Array(category='moment of force',values=[],unit='N.m'))

    def __attrs_post_init__(self):
        expected_length = len(self.speeds)
        all_fields = list(attr.fields_dict(self.__class__).keys())
        # torques is optional, so it can be empty or have the expected length
        fields_to_check = [field for field in all_fields if field != 'torques']
        if any(len(getattr(self, field)) != expected_length for field in fields_to_check):
            msg = (
                f"speeds, void_fractions, flow_rates, pressure_boosts, heads, efficiencies and powers must have the "
                f"same size, got:\n"
                f"    - {len(self.speeds)} items for speeds\n"
                f"    - {len(self.void_fractions)} items for void_fractions\n"
                f"    - {len(self.flow_rates)} items for flow_rates\n"
                f"    - {len(self.pressure_boosts)} items for pressure_boosts\n"
                f"    - {len(self.heads)} items for heads\n"
                f"    - {len(self.efficiencies)} items for efficiencies\n"
                f"    - {len(self.powers)} items for powers\n"
            )
            raise ValueError(msg)

        # Validate torques separately: if not empty, it must have the expected length
        torques_length = len(self.torques)
        if torques_length != 0 and torques_length != expected_length:
            msg = (
                f"torques must be either empty or have the same size as other fields, got:\n"
                f"    - {expected_length} items expected\n"
                f"    - {torques_length} items for torques\n"
            )
            raise ValueError(msg)

# fmt: on


@attr.s(frozen=True, slots=True, auto_attribs=True)
class PumpEquipmentDescription:
    """
    .. include:: /alfacase_definitions/PumpEquipmentDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dimensionless.txt
    """

    position: ScalarDescriptionType = attrib_scalar(category="length")
    flow_direction: constants.FlowDirection = attrib_enum(
        default=constants.FlowDirection.Forward
    )
    thermal_efficiency: ScalarDescriptionType = attrib_scalar(
        default=Scalar(100.0, "%")
    )
    thermal_efficiency_model: constants.PumpThermalEfficiencyModel = attrib_enum(
        default=constants.PumpThermalEfficiencyModel.Constant
    )

    type: constants.PumpType = attrib_enum(default=constants.PumpType.ConstantPressure)

    # Constant Pressure Boost Pump
    pressure_boost: ScalarDescriptionType = attrib_scalar(
        category="pressure", default=Scalar(1.0e5, "Pa")
    )

    # Rod Pump
    plunger_diameter: ScalarDescriptionType = attrib_scalar(
        category="length", default=Scalar("length", 0.01, "m")
    )
    stroke_length: ScalarDescriptionType = attrib_scalar(
        category="length", default=Scalar("length", 1.0, "m")
    )
    pump_speed: ScalarDescriptionType = attrib_scalar(
        category="stroke frequency", default=Scalar("stroke frequency", 10.0, "spm")
    )
    slip_coefficient: ScalarDescriptionType = attrib_scalar(
        category="slip coefficient",
        default=Scalar("slip coefficient", 1.0e-12, "m3/Pa.s"),
    )
    volumetric_efficiency: ScalarDescriptionType = attrib_scalar(
        category="dimensionless", default=Scalar("dimensionless", 1.0, "-")
    )

    # Advanced (Table Interpolation) Pump
    table: TablePumpDescription = attrib_instance(TablePumpDescription)
    speed_curve: SpeedCurveDescription = attrib_instance(SpeedCurveDescription)
    speed_curve_interpolation_type: constants.InterpolationType = attrib_enum(
        default=constants.InterpolationType.Constant
    )
    speed_type: constants.PumpSpeedType = attrib_enum(
        default=constants.PumpSpeedType.Constant
    )
    constant_speed: ScalarDescriptionType = attrib_scalar(
        category="angle per time", default=Scalar(500, "rpm")
    )
    # Default viscosity and density for water
    pcp_reference_viscosity: ScalarDescriptionType = attrib_scalar(
        category="dynamic viscosity", default=Scalar("dynamic viscosity", 0.001, "Pa.s")
    )
    pcp_reference_density: ScalarDescriptionType = attrib_scalar(
        category="density", default=Scalar("density", 1000.0, "kg/m3")
    )
    pcp_reference_temperature: ScalarDescriptionType = attrib_scalar(
        category="temperature", default=Scalar("temperature", 60, "degC")
    )
    pcp_viscosity_correction_enabled: bool = attr.ib(
        default=False, validator=instance_of(bool)
    )
    # Electric Submersible Pump
    esp_table: TablePumpDescription = attrib_instance(TablePumpDescription)
    # [[[cog
    # cog_out_multi_input("esp_speed", "angle per time", 0.0, "Hz")
    # ]]]
    # fmt: off
    esp_speed_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    esp_speed: ScalarDescriptionType = attrib_scalar(
        default=Scalar('angle per time', 0.0, 'Hz')
    )
    esp_speed_curve: Curve = attrib_curve(
        default=Curve(Array('angle per time', [], 'Hz'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: 3330bf2c8913524c6628ce98592057ac)
    esp_number_of_stages: int = attr.ib(default=1, validator=instance_of(int))
    esp_reference_density: ScalarDescriptionType = attrib_scalar(
        category="density", default=Scalar(0.0, "kg/m3")
    )
    esp_manufacturer: str | None = attr.ib(
        default="",
        validator=optional(instance_of(str)),  # type:ignore[arg-type]
    )
    esp_model: str = attr.ib(default="", validator=instance_of(str))
    esp_viscosity_model: constants.PumpViscosityModel = attrib_enum(
        default=constants.PumpViscosityModel.NoModel
    )
    density_correction_enabled: bool = attr.ib(
        default=False, validator=instance_of(bool)
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class CompressorPressureTableDescription:
    """
    :ivar corrected_mass_flow_rate_entries:
        Equivalent to `m * (T/T_ref)**0.5 / (P/P_ref)`

    .. include:: /alfacase_definitions/CompressorPressureTableDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_angle_per_time.txt
    .. include:: /alfacase_definitions/list_of_unit_for_mass_flow_rate.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dimensionless.txt
    """

    speed_entries: ArrayDescriptionType = attrib_array(
        Array([0], "rpm"), category="angle per time"
    )
    corrected_mass_flow_rate_entries: ArrayDescriptionType = attrib_array(
        Array([0], "kg/s")
    )
    pressure_ratio_table: ArrayDescriptionType = attrib_array(Array([1.0], "-"))
    isentropic_efficiency_table: ArrayDescriptionType = attrib_array(Array([1.0], "-"))

    def __attrs_post_init__(self):
        expected_length = len(self.speed_entries)
        all_fields = list(attr.fields_dict(self.__class__).keys())
        if any(len(getattr(self, field)) != expected_length for field in all_fields):
            msg = (
                f"speed_entries, corrected_mass_flow_rate_entries, pressure_ratio_table and isentropic_efficiency_table must have the same size, got:\n"
                f"    - {len(self.speed_entries)} items for speed_entries\n"
                f"    - {len(self.corrected_mass_flow_rate_entries)} items for corrected_mass_flow_rate_entries\n"
                f"    - {len(self.pressure_ratio_table)} items for pressure_ratio_table\n"
                f"    - {len(self.isentropic_efficiency_table)} items for isentropic_efficiency_table\n"
            )
            raise ValueError(msg)

    @pressure_ratio_table.validator
    def _validate_pressure_ratio_table(self, attribute, value):
        pressure_ratio = np.array(value.GetValues("-"))
        assert np.all(pressure_ratio > 0), "Pressure Ratio must be greater than 0"

    @isentropic_efficiency_table.validator
    def _validate_isentropic_efficiency_table(self, attribute, value):
        isen_eff = np.array(value.GetValues("-"))
        assert np.all(np.logical_and(isen_eff > 0, isen_eff <= 1.0)), (
            "Isentropic efficiency must be greater than 0 and lower or equal to 1"
        )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class CompressorEquipmentDescription:
    """
    .. include:: /alfacase_definitions/CompressorEquipmentDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    .. include:: /alfacase_definitions/list_of_unit_for_temperature.txt
    .. include:: /alfacase_definitions/list_of_unit_for_angle_per_time.txt
    """

    position: ScalarDescriptionType = attrib_scalar(category="length")
    speed_curve: SpeedCurveDescription = attrib_instance(SpeedCurveDescription)
    reference_pressure: ScalarDescriptionType = attrib_scalar(
        default=Scalar(1.0, "bar")
    )
    reference_temperature: ScalarDescriptionType = attrib_scalar(
        default=Scalar(25, "degC")
    )
    constant_speed: ScalarDescriptionType = attrib_scalar(
        default=Scalar(500, "rpm"), category="angle per time"
    )
    compressor_type: constants.CompressorSpeedType = attrib_enum(
        default=constants.CompressorSpeedType.SpeedCurve
    )
    speed_curve_interpolation_type: constants.InterpolationType = attrib_enum(
        default=constants.InterpolationType.Constant
    )
    flow_direction: constants.FlowDirection = attrib_enum(
        default=constants.FlowDirection.Forward
    )
    table: CompressorPressureTableDescription = attrib_instance(
        CompressorPressureTableDescription
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class CvTableDescription:
    """
    .. include:: /alfacase_definitions/CvTableDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_dimensionless.txt
    .. include:: /alfacase_definitions/list_of_unit_for_flow_coefficient.txt
    """

    opening: ArrayDescriptionType = attrib_array(default=Array([], "-"))
    flow_coefficient: ArrayDescriptionType = attrib_array(
        default=Array([], "(galUS/min)/(psi^0.5)")
    )

    def __attrs_post_init__(self):
        if len(self.flow_coefficient) != len(self.opening):
            msg = (
                f"Opening and Flow Coefficient must have the same size, got {len(self.flow_coefficient)} "
                f"items for flow_coefficient and {len(self.opening)} for opening"
            )
            raise ValueError(msg)


@attr.s(frozen=True, slots=True, auto_attribs=True)
class PigEquipmentDescription:
    """
    .. include:: /alfacase_definitions/PigEquipmentDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_mass.txt
    .. include:: /alfacase_definitions/list_of_unit_for_force.txt
    .. include:: /alfacase_definitions/list_of_unit_for_force_per_velocity.txt
    .. include:: /alfacase_definitions/list_of_unit_for_force_per_velocity_squared.txt
    """

    diameter: ScalarDescriptionType = attrib_scalar(category="diameter")
    position: ScalarDescriptionType = attrib_scalar(category="length")

    launch_times: ArrayDescriptionType = attrib_array(default=Array([0.0], "s"))

    # [[[cog
    # cog_out_multi_input("mass", "mass", 140.0, "kg")
    # ]]]
    # fmt: off
    mass_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    mass: ScalarDescriptionType = attrib_scalar(
        default=Scalar('mass', 140.0, 'kg')
    )
    mass_curve: Curve = attrib_curve(
        default=Curve(Array('mass', [], 'kg'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: 8f230dea4c25e73a7241b001a0d616c5)

    # [[[cog
    # cog_out_multi_input("static_force", "force", 1000.0, "N")
    # ]]]
    # fmt: off
    static_force_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    static_force: ScalarDescriptionType = attrib_scalar(
        default=Scalar('force', 1000.0, 'N')
    )
    static_force_curve: Curve = attrib_curve(
        default=Curve(Array('force', [], 'N'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: 5be9fe6a006631f898a938b6144f17c0)

    # [[[cog
    # cog_out_multi_input("wall_friction", "force per velocity", 1000.0, "N.s/m")
    # ]]]
    # fmt: off
    wall_friction_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    wall_friction: ScalarDescriptionType = attrib_scalar(
        default=Scalar('force per velocity', 1000.0, 'N.s/m')
    )
    wall_friction_curve: Curve = attrib_curve(
        default=Curve(Array('force per velocity', [], 'N.s/m'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: 2d467fe5170f6b612e85d2d7697ffa39)

    # [[[cog
    # cog_out_multi_input("linear_friction", "force per velocity", 10.0, "N.s/m")
    # ]]]
    # fmt: off
    linear_friction_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    linear_friction: ScalarDescriptionType = attrib_scalar(
        default=Scalar('force per velocity', 10.0, 'N.s/m')
    )
    linear_friction_curve: Curve = attrib_curve(
        default=Curve(Array('force per velocity', [], 'N.s/m'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: 8c6aa94dca2ba92604b895ad732c8805)

    # [[[cog
    # cog_out_multi_input("quadratic_friction", "force per velocity squared", 0.0, "N.s2/m2")
    # ]]]
    # fmt: off
    quadratic_friction_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    quadratic_friction: ScalarDescriptionType = attrib_scalar(
        default=Scalar('force per velocity squared', 0.0, 'N.s2/m2')
    )
    quadratic_friction_curve: Curve = attrib_curve(
        default=Curve(Array('force per velocity squared', [], 'N.s2/m2'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: c0def0cea6e15a916eb134d0b8cb0938)

    trap_mode: constants.PigTrappingMode = attrib_enum(
        default=constants.PigTrappingMode.Automatic
    )
    trap_position: ScalarDescriptionType = attrib_scalar(
        default=Scalar(0.0, "m"), category="length"
    )
    trap_pipe_name: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )
    route_mode: constants.PigRoutingMode = attrib_enum(
        default=constants.PigRoutingMode.Automatic
    )
    pipe_route_names: list[str] | None = attr.ib(
        default=None, validator=optional(list_of_strings)
    )

    @diameter.validator
    def _validate_diameter(self, attribute, value):
        assert (
            isinstance(value, ScalarDescriptionType)
            and value.GetCategory() == "diameter"
        ), "Invalid diameter"


@attr.s(frozen=True, slots=True, auto_attribs=True)
class ValveEquipmentDescription:
    """
    .. include:: /alfacase_definitions/ValveEquipmentDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dimensionless.txt
    """

    position: ScalarDescriptionType = attrib_scalar(category="length")
    type: constants.ValveType = attrib_enum(default=constants.ValveType.PerkinsValve)
    diameter: ScalarDescriptionType = attrib_scalar(
        default=Scalar("diameter", 0.01, "m")
    )
    flow_direction: constants.FlowDirection = attrib_enum(
        default=constants.FlowDirection.Forward
    )

    # When ValveType is not CheckValve
    opening_type: constants.ValveOpeningType = attrib_enum(
        default=constants.ValveOpeningType.ConstantOpening
    )
    # --> When ValveOpeningType.ConstantOpening
    opening: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 100, "%")
    )
    # --> When ValveOpeningType.TableInterpolation
    opening_curve_interpolation_type: constants.InterpolationType = attrib_enum(
        default=constants.InterpolationType.Constant
    )
    opening_curve: Curve = attrib_curve(
        default=Curve(Array("dimensionless", [], "-"), Array("time", [], "s"))
    )
    # When ValveType.ChokeValveWithFlowCoefficient
    cv_table: CvTableDescription = attrib_instance(CvTableDescription)

    @diameter.validator
    def _validate_diameter(self, attribute, value):
        assert (
            isinstance(value, ScalarDescriptionType)
            and value.GetCategory() == "diameter"
        ), "Invalid diameter"


@attr.s(frozen=True, slots=True, auto_attribs=True)
class LeakEquipmentDescription:
    """
    .. include:: /alfacase_definitions/LeakEquipmentDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dimensionless.txt
    """

    position: ScalarDescriptionType = attrib_scalar(category="length")
    location: constants.LeakLocation = attrib_enum(default=constants.LeakLocation.Main)
    model: constants.LeakModel = attrib_enum(default=constants.LeakModel.Orifice)
    type: constants.LeakType = attrib_enum(default=constants.LeakType.Internal)

    # Perkins model parameters
    diameter: ScalarDescriptionType = attrib_scalar(
        default=Scalar("diameter", 0.05, "m")
    )
    discharge_coefficient: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 0.85, "-")
    )

    # Flow coefficient model parameter
    cv_table: CvTableDescription = attrib_instance(CvTableDescription)

    # Gas-Lift Valve parameters
    # diameter and discharge_coefficient are also a gas-lift valve parameter, but they are already defined
    gas_lift_valve_opening_type: constants.GasLiftValveOpeningType = attrib_enum(
        default=constants.GasLiftValveOpeningType.MinimumPressureDifference
    )

    # Gas-lift parameters of minimum pressure difference opening type
    minimum_pressure_difference: ScalarDescriptionType = attrib_scalar(
        default=Scalar("pressure", 0.0, "Pa")
    )

    # Gas-lift parameters of pressure operated opening type
    bellows_reference_pressure: ScalarDescriptionType = attrib_scalar(
        default=Scalar("pressure", 10, "bar")
    )
    bellows_reference_temperature: ScalarDescriptionType = attrib_scalar(
        default=Scalar("temperature", 15, "degC")
    )
    port_to_bellows_area_ratio: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 0.1, "-")
    )

    # Parameters of leak opening
    # [[[cog
    # cog_out_multi_input("opening", "dimensionless", 1.0, "-")
    # ]]]
    # fmt: off
    opening_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    opening: ScalarDescriptionType = attrib_scalar(
        default=Scalar('dimensionless', 1.0, '-')
    )
    opening_curve: Curve = attrib_curve(
        default=Curve(Array('dimensionless', [], '-'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: 00e7e1460b89e8da38d5506d7ace188a)

    target_pipe_name: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )
    target_position: ScalarDescriptionType = attrib_scalar(default=Scalar(0.0, "m"))
    target_location: constants.LeakLocation = attrib_enum(
        default=constants.LeakLocation.Main
    )

    backflow: bool = attr.ib(default=False, validator=instance_of(bool))
    backpressure: ScalarDescriptionType = attrib_scalar(default=Scalar(1.0, "bar"))

    @diameter.validator
    def _validate_diameter(self, attribute, value):
        assert (
            isinstance(value, ScalarDescriptionType)
            and value.GetCategory() == "diameter"
        ), "Invalid diameter"


@attr.s(frozen=True, slots=True, kw_only=True, auto_attribs=True)
class IPRCurveDescription:
    """
    .. include:: /alfacase_definitions/IPRCurveDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    .. include:: /alfacase_definitions/list_of_unit_for_standard_volume_per_time.txt

    """

    pressure_difference: ArrayDescriptionType = attr.ib(
        default=Array([0.0], "Pa"), validator=instance_of(ArrayDescriptionType)
    )
    flow_rate: ArrayDescriptionType = attr.ib(
        default=Array([0.0], "sm3/d"), validator=instance_of(ArrayDescriptionType)
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class CommonIPR:
    well_index_phase: constants.WellIndexPhaseType = attrib_enum(
        default=constants.WellIndexPhaseType.Oil
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class LinearIPRDescription(CommonIPR):
    """
    .. include:: /alfacase_definitions/LinearIPRDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    .. include:: /alfacase_definitions/list_of_unit_for_productivity_index.txt
    """

    min_pressure_difference: ScalarDescriptionType = attrib_scalar(
        default=Scalar(0.0, "Pa")
    )

    # [[[cog
    # cog_out_multi_input("well_index", "productivity index", 24.0, "m3/bar.d")
    # ]]]
    # fmt: off
    well_index_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    well_index: ScalarDescriptionType = attrib_scalar(
        default=Scalar('productivity index', 24.0, 'm3/bar.d')
    )
    well_index_curve: Curve = attrib_curve(
        default=Curve(Array('productivity index', [], 'm3/bar.d'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: f9b27bcce53cda44e6016aae8ae4310a)


@attr.s(frozen=True, slots=True, auto_attribs=True)
class VogelIPRDescription(CommonIPR):
    """
    .. include:: /alfacase_definitions/VogelIPRDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    .. include:: /alfacase_definitions/list_of_unit_for_standard_volume_per_time.txt
    """

    min_pressure_difference: ScalarDescriptionType = attrib_scalar(
        default=Scalar(0.0, "Pa")
    )

    # [[[cog
    # cog_out_multi_input("well_max_flow_rate", "standard volume per time", 1.0, "sm3/d")
    # ]]]
    # fmt: off
    well_max_flow_rate_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    well_max_flow_rate: ScalarDescriptionType = attrib_scalar(
        default=Scalar('standard volume per time', 1.0, 'sm3/d')
    )
    well_max_flow_rate_curve: Curve = attrib_curve(
        default=Curve(Array('standard volume per time', [], 'sm3/d'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: d3d52ce629999478d7a8aa9ed7fc1c51)


@attr.s(frozen=True, slots=True, auto_attribs=True)
class FetkovichIPRDescription(CommonIPR):
    """
    .. include:: /alfacase_definitions/FetkovichIPRDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    .. include:: /alfacase_definitions/list_of_unit_for_productivity_index.txt
    """

    min_pressure_difference: ScalarDescriptionType = attrib_scalar(
        default=Scalar(0.0, "Pa")
    )
    bubble_point_pressure: ScalarDescriptionType = attrib_scalar(
        default=Scalar(0.0, "Pa")
    )

    # [[[cog
    # cog_out_multi_input("well_index", "productivity index", 24.0, "m3/bar.d")
    # ]]]
    # fmt: off
    well_index_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    well_index: ScalarDescriptionType = attrib_scalar(
        default=Scalar('productivity index', 24.0, 'm3/bar.d')
    )
    well_index_curve: Curve = attrib_curve(
        default=Curve(Array('productivity index', [], 'm3/bar.d'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: f9b27bcce53cda44e6016aae8ae4310a)


@attr.s(frozen=True, slots=True, auto_attribs=True)
class ForchheimerIPRDescription(CommonIPR):
    """
    .. include:: /alfacase_definitions/ForchheimerIPRDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    .. include:: /alfacase_definitions/list_of_unit_for_forchheimer_linear_productivity_index.txt
    .. include:: /alfacase_definitions/list_of_unit_for_forchheimer_quadratic_productivity_index.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dynamic_viscosity.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dimensionless.txt
    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_permeability_rock.txt
    .. include:: /alfacase_definitions/list_of_unit_for_nonDarcy_flow_coefficient.txt
    """

    calculate_coeff_option: constants.ForchheimerCoefficientsOption = attrib_enum(
        default=constants.ForchheimerCoefficientsOption.ReservoirParameters
    )
    well_index_phase: constants.WellIndexPhaseType = attrib_enum(
        default=constants.WellIndexPhaseType.Gas
    )
    min_pressure_difference: ScalarDescriptionType = attrib_scalar(
        default=Scalar(0.0, "Pa")
    )
    gas_viscosity: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dynamic viscosity", 0.0, "Pa.s")
    )
    gas_z_factor: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 0.0, "-")
    )
    reservoir_permeability: ScalarDescriptionType = attrib_scalar(
        default=Scalar("permeability rock", 0.0, "m2")
    )
    drainage_radius: ScalarDescriptionType = attrib_scalar(
        default=Scalar("length", 0.0, "m")
    )
    well_radius: ScalarDescriptionType = attrib_scalar(
        default=Scalar("length", 0.0, "m")
    )
    well_skin_factor: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 0.0, "-")
    )
    non_darcy_parameter: ScalarDescriptionType = attrib_scalar(
        default=Scalar("nonDarcy flow coefficient", 0.0, "Pa.s/m6")
    )

    B_coeff: ScalarDescriptionType = attrib_scalar(
        default=Scalar("forchheimer linear productivity index", 0.0, "Pa2.s/scm")
    )
    C_coeff: ScalarDescriptionType = attrib_scalar(
        default=Scalar("forchheimer quadratic productivity index", 0.0, "Pa2.s2/scm2")
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class TableIPRDescription(CommonIPR):
    """
    .. include:: /alfacase_definitions/TableIPRDescription.txt
    """

    table: IPRCurveDescription = attrib_instance(IPRCurveDescription)


@attr.s(frozen=True, slots=True, auto_attribs=True)
class IPRModelsDescription:
    """
    :ivar linear_models:
        A dictionary with the name of the IPR and the instance of the IPR Model.

    :ivar vogel_models:
        A dictionary with the name of the IPR and the instance of the IPR Model.

    :ivar fetkovich_models:
           A dictionary with the name of the IPR and the instance of the IPR Model.

    :ivar forchheimer_models:
        A dictionary with the name of the IPR and the instance of the IPR Model.

    :ivar table_models:

    .. include:: /alfacase_definitions/IPRModelsDescription.txt
    """

    linear_models: dict[str, LinearIPRDescription] = attr.ib(
        default=attr.Factory(dict), validator=dict_of(LinearIPRDescription)
    )
    vogel_models: dict[str, VogelIPRDescription] = attr.ib(
        default=attr.Factory(dict), validator=dict_of(VogelIPRDescription)
    )
    fetkovich_models: dict[str, FetkovichIPRDescription] = attr.ib(
        default=attr.Factory(dict), validator=dict_of(FetkovichIPRDescription)
    )
    forchheimer_models: dict[str, ForchheimerIPRDescription] = attr.ib(
        default=attr.Factory(dict), validator=dict_of(ForchheimerIPRDescription)
    )
    table_models: dict[str, TableIPRDescription] = attr.ib(
        default=attr.Factory(dict), validator=dict_of(TableIPRDescription)
    )


@attr.s(slots=True, auto_attribs=True)
class ReservoirInflowEquipmentDescription(_PressureSourceCommon):
    """
    .. include:: /alfacase_definitions/ReservoirInflowEquipmentDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    """

    start: ScalarDescriptionType = attrib_scalar(category="length")
    length: ScalarDescriptionType = attrib_scalar(category="length")
    productivity_ipr: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )
    injectivity_ipr: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class HeatSourceEquipmentDescription:
    """
    .. include:: /alfacase_definitions/HeatSourceEquipmentDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_power.txt
    """

    start: ScalarDescriptionType = attrib_scalar(category="length")
    length: ScalarDescriptionType = attrib_scalar(category="length")

    # [[[cog
    # cog_out_multi_input("power", "power", 0, 'W')
    # ]]]
    # fmt: off
    power_input_type: constants.MultiInputType = attrib_enum(default=constants.MultiInputType.Constant)
    power: ScalarDescriptionType = attrib_scalar(
        default=Scalar('power', 0, 'W')
    )
    power_curve: Curve = attrib_curve(
        default=Curve(Array('power', [], 'W'), Array('time', [], 's'))
    )
    # fmt: on
    # [[[end]]] (checksum: 1c2f1851f9156238464f93070019929c)


@attr.s(slots=True, auto_attribs=True)
class NearWellEquipmentDescription:
    """
    .. include:: /alfacase_definitions/NearWellEquipmentDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_volume_fraction.txt
    .. include:: /alfacase_definitions/list_of_unit_for_permeability_rock.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dimensionless.txt
    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    .. include:: /alfacase_definitions/list_of_unit_for_temperature.txt
    """

    start: ScalarDescriptionType = attrib_scalar(category="length")
    fluid: str | None = attr.ib(default=None, validator=optional(instance_of(str)))
    material: str | None = attr.ib(default=None, validator=optional(instance_of(str)))

    influence_radius: ScalarDescriptionType = attrib_scalar(
        default=Scalar("length", 100.0, "m")
    )
    reservoir_thickness: ScalarDescriptionType = attrib_scalar(
        default=Scalar("length", 10.0, "m")
    )
    radial_divisions: IntDescriptionType = attr.ib(
        default=20, validator=instance_of(IntDescriptionType)
    )
    angular_divisions: IntDescriptionType = attr.ib(
        default=4, validator=instance_of(IntDescriptionType)
    )

    porosity_at_well: ScalarDescriptionType = attrib_scalar(
        default=Scalar("volume fraction", 0.2, "-")
    )
    porosity_at_influence_radius: ScalarDescriptionType = attrib_scalar(
        default=Scalar("volume fraction", 0.2, "-")
    )
    base_permeability: ScalarDescriptionType = attrib_scalar(
        default=Scalar("permeability rock", 1.0e-13, "m2")
    )
    permeability_anisotropy_ratio: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 1.0, "-")
    )
    permeability_porosity_coefficient: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 0.0, "-")
    )

    connate_water_saturation: ScalarDescriptionType = attrib_scalar(
        default=Scalar("volume fraction", 0.0, "-")
    )
    residual_oil_saturation: ScalarDescriptionType = attrib_scalar(
        default=Scalar("volume fraction", 0.0, "-")
    )
    water_corey_exponent: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 2.0, "-")
    )
    oil_corey_exponent: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 2.0, "-")
    )
    water_corey_endpoint: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 1.0, "-")
    )
    oil_corey_endpoint: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 1.0, "-")
    )

    initial_temperature: ScalarDescriptionType = attrib_scalar(
        default=Scalar("temperature", 50.0, "degC")
    )
    initial_composition_type: constants.NearWellCompositionType = attrib_enum(
        default=constants.NearWellCompositionType.OilSaturation
    )
    initial_composition: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 1.0, "-")
    )

    reservoir_pressure: ScalarDescriptionType = attrib_scalar(
        default=Scalar("pressure", 60.0, "bar")
    )
    reservoir_temperature: ScalarDescriptionType = attrib_scalar(
        default=Scalar("temperature", 50.0, "degC")
    )
    reservoir_composition_type: constants.NearWellCompositionType = attrib_enum(
        default=constants.NearWellCompositionType.OilSaturation
    )
    reservoir_composition: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 1.0, "-")
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class PipeSegmentsDescription:
    """
    .. include:: /alfacase_definitions/PipeSegmentsDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt

    .. include:: /alfacase_definitions/list_of_unit_for_roughness.txt
    """

    start_positions: ArrayDescriptionType | None = attr.ib(
        validator=optional(instance_of(ArrayDescriptionType)), default=None
    )
    diameters: ArrayDescriptionType | None = attr.ib(
        validator=optional(instance_of(ArrayDescriptionType)), default=None
    )
    roughnesses: ArrayDescriptionType | None = attr.ib(
        validator=optional(instance_of(ArrayDescriptionType)), default=None
    )
    wall_names: list[str | None] | None = attr.ib(
        default=None, validator=optional(list_of_strings)
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class ReferencedPressureContainerDescription:
    """
    .. include:: /alfacase_definitions/ReferencedPressureContainerDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    """

    reference_coordinate: ScalarDescriptionType = attr.ib(default=Scalar(0.0, "m"))
    positions: ArrayDescriptionType = attr.ib(default=Array([0.0], "m"))
    pressures: ArrayDescriptionType = attr.ib(default=Array([1e5], "Pa"))


@attr.s(frozen=True, slots=True, auto_attribs=True)
class PressureContainerDescription:
    """
    .. include:: /alfacase_definitions/PressureContainerDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    """

    positions: ArrayDescriptionType = attr.ib(default=Array([0.0], "m"))
    pressures: ArrayDescriptionType = attr.ib(default=Array([1e5], "Pa"))


@attr.s(frozen=True, slots=True, auto_attribs=True)
class InitialPressuresDescription:
    """
    .. include:: /alfacase_definitions/InitialPressuresDescription.txt
    """

    position_input_type: constants.TableInputType = attrib_enum(
        default=constants.TableInputType.length
    )
    table_x: ReferencedPressureContainerDescription = attr.ib(
        default=ReferencedPressureContainerDescription()
    )
    table_y: ReferencedPressureContainerDescription = attr.ib(
        default=ReferencedPressureContainerDescription()
    )
    table_length: PressureContainerDescription = attr.ib(
        default=PressureContainerDescription()
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class ReferencedVolumeFractionsContainerDescription:
    """
    .. include:: /alfacase_definitions/ReferencedVolumeFractionsContainerDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dimensionless.txt
    """

    reference_coordinate: ScalarDescriptionType = attr.ib(default=Scalar(0.0, "m"))
    positions: ArrayDescriptionType = attr.ib(default=Array([], "m"))
    fractions: dict[PhaseName, ArrayDescriptionType] = attr.ib(default={})


@attr.s(frozen=True, slots=True, auto_attribs=True)
class VolumeFractionsContainerDescription:
    """
    .. include:: /alfacase_definitions/VolumeFractionsContainerDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dimensionless.txt
    """

    positions: ArrayDescriptionType = attr.ib(default=Array([0.0], "m"))
    fractions: dict[PhaseName, ArrayDescriptionType] = attr.ib(
        default={
            constants.FLUID_GAS: Array([0.1], "-"),
            constants.FLUID_OIL: Array([0.9], "-"),
        },
        validator=dict_of_array,
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class InitialVolumeFractionsDescription:
    """
    .. include:: /alfacase_definitions/InitialVolumeFractionsDescription.txt
    """

    position_input_type: constants.TableInputType = attrib_enum(
        default=constants.TableInputType.length
    )
    table_x: ReferencedVolumeFractionsContainerDescription = attr.ib(
        default=ReferencedVolumeFractionsContainerDescription()
    )
    table_y: ReferencedVolumeFractionsContainerDescription = attr.ib(
        default=ReferencedVolumeFractionsContainerDescription()
    )
    table_length: VolumeFractionsContainerDescription = attr.ib(
        default=VolumeFractionsContainerDescription()
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class ReferencedTracersMassFractionsContainerDescription:
    """
    .. include:: /alfacase_definitions/ReferencedTracersMassFractionsContainerDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dimensionless.txt
    """

    reference_coordinate: ScalarDescriptionType = attr.ib(default=Scalar(0.0, "m"))
    positions: ArrayDescriptionType = attr.ib(default=Array([], "m"))
    tracers_mass_fractions: list[ArrayDescriptionType] = attr.ib(default=[])


@attr.s(frozen=True, slots=True, auto_attribs=True)
class TracersMassFractionsContainerDescription:
    """
    .. include:: /alfacase_definitions/TracersMassFractionsContainerDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dimensionless.txt
    """

    positions: ArrayDescriptionType = attr.ib(default=Array([], "m"))
    tracers_mass_fractions: list[ArrayDescriptionType] = attr.ib(default=[])


@attr.s(frozen=True, slots=True, auto_attribs=True)
class InitialTracersMassFractionsDescription:
    """
    .. include:: /alfacase_definitions/InitialTracersMassFractionsDescription.txt
    """

    position_input_type: constants.TableInputType = attrib_enum(
        default=constants.TableInputType.length
    )
    table_x: ReferencedTracersMassFractionsContainerDescription = attr.ib(
        default=ReferencedTracersMassFractionsContainerDescription()
    )
    table_y: ReferencedTracersMassFractionsContainerDescription = attr.ib(
        default=ReferencedTracersMassFractionsContainerDescription()
    )
    table_length: TracersMassFractionsContainerDescription = attr.ib(
        default=TracersMassFractionsContainerDescription()
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class ReferencedVelocitiesContainerDescription:
    """
    .. include:: /alfacase_definitions/ReferencedVelocitiesContainerDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_velocity.txt
    """

    reference_coordinate: ScalarDescriptionType = attr.ib(default=Scalar(0.0, "m"))
    positions: ArrayDescriptionType = attr.ib(default=Array([], "m"))
    velocities: dict[PhaseName, ArrayDescriptionType] = attr.ib(default={})


@attr.s(frozen=True, slots=True, auto_attribs=True)
class VelocitiesContainerDescription:
    """
    .. include:: /alfacase_definitions/VelocitiesContainerDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_velocity.txt
    """

    positions: ArrayDescriptionType = attr.ib(default=Array([0.0], "m"))
    velocities: dict[PhaseName, ArrayDescriptionType] = attr.ib(
        default={
            constants.FLUID_GAS: Array([1e-8], "m/s"),
            constants.FLUID_OIL: Array([1e-8], "m/s"),
        },
        validator=dict_of_array,
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class InitialVelocitiesDescription:
    """
    .. include:: /alfacase_definitions/InitialVelocitiesDescription.txt
    """

    position_input_type: constants.TableInputType = attrib_enum(
        default=constants.TableInputType.length
    )
    table_x: ReferencedVelocitiesContainerDescription = attr.ib(
        default=ReferencedVelocitiesContainerDescription()
    )
    table_y: ReferencedVelocitiesContainerDescription = attr.ib(
        default=ReferencedVelocitiesContainerDescription()
    )
    table_length: VelocitiesContainerDescription = attr.ib(
        default=VelocitiesContainerDescription()
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class ReferencedTemperaturesContainerDescription:
    """
    .. include:: /alfacase_definitions/ReferencedTemperaturesContainerDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_temperature.txt
    """

    reference_coordinate: ScalarDescriptionType = attr.ib(default=Scalar(0.0, "m"))
    positions: ArrayDescriptionType = attr.ib(default=Array([], "m"))
    temperatures: ArrayDescriptionType = attr.ib(default=Array([], "K"))


@attr.s(frozen=True, slots=True, auto_attribs=True)
class TemperaturesContainerDescription:
    """
    .. include:: /alfacase_definitions/TemperaturesContainerDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_temperature.txt
    """

    positions: ArrayDescriptionType = attr.ib(default=Array([0.0], "m"))
    temperatures: ArrayDescriptionType = attr.ib(
        default=Array([constants.DEFAULT_TEMPERATURE_IN_K], "K")
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class InitialTemperaturesDescription:
    """
    .. include:: /alfacase_definitions/InitialTemperaturesDescription.txt
    """

    position_input_type: constants.TableInputType = attrib_enum(
        default=constants.TableInputType.length
    )
    table_x: ReferencedTemperaturesContainerDescription = attr.ib(
        default=ReferencedTemperaturesContainerDescription()
    )
    table_y: ReferencedTemperaturesContainerDescription = attr.ib(
        default=ReferencedTemperaturesContainerDescription()
    )
    table_length: TemperaturesContainerDescription = attr.ib(
        default=TemperaturesContainerDescription()
    )


@attr.s(slots=True, kw_only=True, auto_attribs=True)
class InitialConditionsDescription:
    """
    .. include:: /alfacase_definitions/InitialConditionsDescription.txt
    """

    pressures: InitialPressuresDescription = attr.ib(
        default=InitialPressuresDescription()
    )
    volume_fractions: InitialVolumeFractionsDescription = attr.ib(
        default=InitialVolumeFractionsDescription()
    )
    tracers_mass_fractions: InitialTracersMassFractionsDescription = attr.ib(
        default=InitialTracersMassFractionsDescription()
    )
    velocities: InitialVelocitiesDescription = attr.ib(
        default=InitialVelocitiesDescription()
    )
    temperatures: InitialTemperaturesDescription = attr.ib(
        default=InitialTemperaturesDescription()
    )
    fluid: str | None = attr.ib(default=None, validator=optional(instance_of(str)))


@attr.s(frozen=True, auto_attribs=True)
class InitialConditionArrays:
    """
    .. include:: /alfacase_definitions/InitialConditionArrays.txt

    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    .. include:: /alfacase_definitions/list_of_unit_for_velocity.txt
    .. include:: /alfacase_definitions/list_of_unit_for_volume_fraction.txt
    .. include:: /alfacase_definitions/list_of_unit_for_temperature.txt
    """

    pressure: ArrayDescriptionType = attr.ib(
        validator=instance_of(ArrayDescriptionType)
    )
    volume_fractions: dict[PhaseName, ArrayDescriptionType] = attr.ib(
        validator=dict_of_array
    )
    velocity: dict[PhaseName, ArrayDescriptionType] = attr.ib(validator=dict_of_array)
    temperature: dict[str, ArrayDescriptionType] = attr.ib(validator=dict_of_array)
    x_coord_center: ArrayDescriptionType | None = attr.ib(
        default=None, validator=optional(instance_of(ArrayDescriptionType))
    )
    x_coord_face: ArrayDescriptionType | None = attr.ib(
        default=None, validator=optional(instance_of(ArrayDescriptionType))
    )


ValueAndUnit: TypeAlias = tuple[float, str]

ValueExpressionAndUnit: TypeAlias = tuple[str | float, str]


@attr.s(frozen=True, slots=True, auto_attribs=True)
class LengthAndElevationDescription:
    """
    Describe a pipe with length and elevation.

    .. include:: /alfacase_definitions/LengthAndElevationDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    """

    length: ArrayDescriptionType = attr.ib(validator=instance_of(ArrayDescriptionType))
    elevation: ArrayDescriptionType = attr.ib(
        validator=instance_of(ArrayDescriptionType)
    )

    def iter_values_and_unit(
        self,
    ) -> Iterator[tuple[ValueExpressionAndUnit, ValueExpressionAndUnit]]:
        """Returns an iterator containing a pair of values with length and elevation along with their units."""
        length_values = _GetArrayDescriptionTypeValues(self.length)
        elevation_values = _GetArrayDescriptionTypeValues(self.elevation)
        for length, elevation in zip(length_values, elevation_values):
            yield (length, self.length.unit), (elevation, self.elevation.unit)


@attr.s(frozen=True, slots=True, auto_attribs=True)
class XAndYDescription:
    """
    Describe a pipe with a sequence of coordinates.

    .. include:: /alfacase_definitions/XAndYDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    """

    x: ArrayDescriptionType = attr.ib(validator=instance_of(ArrayDescriptionType))
    y: ArrayDescriptionType = attr.ib(validator=instance_of(ArrayDescriptionType))

    def iter_values_and_unit(
        self,
    ) -> Iterator[tuple[ValueExpressionAndUnit, ValueExpressionAndUnit]]:
        """Returns a pair of values with the x and y value along with their units."""
        x_values = _GetArrayDescriptionTypeValues(self.x)
        y_values = _GetArrayDescriptionTypeValues(self.y)

        for x, y in zip(x_values, y_values):
            yield (x, self.x.unit), (y, self.y.unit)


def _GetArrayDescriptionTypeValues(
    array: ArrayDescriptionType,
) -> Sequence[float | str]:
    match array:
        case Array():
            return array.GetValues(array.unit)
        case ArrayExpression():
            return array.exprs
        case unreachable:
            assert_never(unreachable)


@attr.s(auto_attribs=True)
class ProfileDescription:
    """
    Describe a pipe by either length and inclination or by X and Y coordinates.

    :ivar length_and_elevation:
        A list of points with the length and elevation.
        The first item *MUST* always be (0, 0), otherwise a ValueError is raised.

    :ivar x_and_y:
        A list of points (X, Y), describing the coordinates.

    .. note:: x_and_y and length_and_elevation are mutually exclusive.

    .. include:: /alfacase_definitions/ProfileDescription.txt

    """

    x_and_y: XAndYDescription | None = attr.ib(default=None)
    length_and_elevation: LengthAndElevationDescription | None = attr.ib(default=None)

    def __attrs_post_init__(self):
        if self.length_and_elevation and self.x_and_y:
            msg = (
                f"length_and_elevation and x_and_y are mutually exclusive and you must configure only one of them, got "
                f"length_and_elevation={self.length_and_elevation} and x_and_y={self.x_and_y}"
            )
            raise ValueError(msg)


@attr.s(auto_attribs=True)
class EquipmentDescription:
    """
    .. include:: /alfacase_definitions/EquipmentDescription.txt
    """

    mass_sources: dict[str, MassSourceEquipmentDescription] = attrib_dict_of(
        MassSourceEquipmentDescription
    )
    pumps: dict[str, PumpEquipmentDescription] = attrib_dict_of(
        PumpEquipmentDescription
    )
    valves: dict[str, ValveEquipmentDescription] = attrib_dict_of(
        ValveEquipmentDescription
    )
    reservoir_inflows: dict[str, ReservoirInflowEquipmentDescription] = attrib_dict_of(
        ReservoirInflowEquipmentDescription
    )
    heat_sources: dict[str, HeatSourceEquipmentDescription] = attrib_dict_of(
        HeatSourceEquipmentDescription
    )
    compressors: dict[str, CompressorEquipmentDescription] = attrib_dict_of(
        CompressorEquipmentDescription
    )
    leaks: dict[str, LeakEquipmentDescription] = attrib_dict_of(
        LeakEquipmentDescription
    )
    pigs: dict[str, PigEquipmentDescription] = attrib_dict_of(PigEquipmentDescription)
    near_wells: dict[str, NearWellEquipmentDescription] = attrib_dict_of(
        NearWellEquipmentDescription
    )


@attr.s(frozen=True, slots=True, kw_only=True, auto_attribs=True)
class EnvironmentPropertyDescription:
    """
    .. include:: /alfacase_definitions/EnvironmentPropertyDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_temperature.txt
    .. include:: /alfacase_definitions/list_of_unit_for_heat_transfer_coefficient.txt
    .. include:: /alfacase_definitions/list_of_unit_for_velocity.txt
    """

    position: ScalarDescriptionType = attrib_scalar(category="length")
    temperature: ScalarDescriptionType = attrib_scalar(category="temperature")
    type: constants.PipeEnvironmentHeatTransferCoefficientModelType = attrib_enum(
        type_=constants.PipeEnvironmentHeatTransferCoefficientModelType
    )
    heat_transfer_coefficient: ScalarDescriptionType = attrib_scalar(
        default=Scalar(0.0, "W/m2.K")
    )
    overall_heat_transfer_coefficient: ScalarDescriptionType = attrib_scalar(
        default=Scalar(0.0, "W/m2.K")
    )
    fluid_velocity: ScalarDescriptionType = attrib_scalar(default=Scalar(0.0, "m/s"))


@attr.s(frozen=True, slots=True, kw_only=True, auto_attribs=True)
class EnvironmentDescription:
    """
    .. include:: /alfacase_definitions/EnvironmentDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    """

    thermal_model: constants.PipeThermalModelType = attrib_enum(
        default=constants.PipeThermalModelType.SteadyState
    )
    position_input_mode: constants.PipeThermalPositionInput = attrib_enum(
        default=constants.PipeThermalPositionInput.Md
    )
    reference_y_coordinate: ScalarDescriptionType = attrib_scalar(
        default=Scalar("length", 0.0, "m")
    )
    md_properties_table: list[EnvironmentPropertyDescription] = attrib_instance_list(
        EnvironmentPropertyDescription
    )
    tvd_properties_table: list[EnvironmentPropertyDescription] = attrib_instance_list(
        EnvironmentPropertyDescription
    )
    wall_layer_n_internal_nodes: IntDescriptionType = attr.ib(
        default=0, validator=instance_of(IntDescriptionType)
    )
    formation_n_layers: IntDescriptionType = attr.ib(
        default=8, validator=instance_of(IntDescriptionType)
    )
    formation_thickness_ratio: ScalarDescriptionType = attrib_scalar(
        category="dimensionless", default=Scalar("dimensionless", 2.0, "-")
    )

    @property
    def properties_table(self):  # pragma: no cover
        if self.position_input_mode == constants.PipeThermalPositionInput.Md:
            return self.md_properties_table
        else:
            return self.tvd_properties_table


def _validate_positive_tuning_factor(
    attribute: "attr.Attribute[ScalarDescriptionType]", value: ScalarDescriptionType
) -> None:
    # Expressions are evaluated only when the case is loaded by the application.
    if isinstance(value, Scalar):
        assert value.GetCategory() == "dimensionless", (
            f"{attribute.name} must be dimensionless, got category {value.GetCategory()!r}"
        )
        factor = value.GetValue("-")
        assert math.isfinite(factor) and factor > 0.0, (
            f"{attribute.name} must be positive and finite, got {factor}"
        )


@attr.s(slots=True, auto_attribs=True)
class PipeDescription:
    """
    :ivar flow_pattern_model:
        Model used to identify the flow pattern along the pipe.
    :ivar regime_capturing_mesh_threshold:
        Mesh threshold used by the regime capturing model. Only used when
        ``flow_pattern_model`` is ``FlowPatternModel.RegimeCapturing``.
    :ivar wall_friction_tuning_factor:
        Multiplier applied to the wall friction factors of the pipe.
        Must be positive. Defaults to 1.0 (no change).
    :ivar interfacial_friction_tuning_factor:
        Multiplier applied to the interfacial friction factors of the pipe.
        Must be positive. Defaults to 1.0 (no change).

    .. include:: /alfacase_definitions/PipeDescription.txt
    """

    name: str = attr.ib(validator=instance_of(str))
    source: str = attr.ib(validator=instance_of(str))
    target: str = attr.ib(validator=instance_of(str))
    source_port: constants.WellConnectionPort | None = attr.ib(
        default=None, validator=optional(in_(constants.WellConnectionPort))
    )
    target_port: constants.WellConnectionPort | None = attr.ib(
        default=None, validator=optional(in_(constants.WellConnectionPort))
    )
    pvt_model: str | None = attr.ib(default=None, validator=optional(instance_of(str)))
    profile: ProfileDescription = attrib_instance(ProfileDescription)
    equipment: EquipmentDescription = attrib_instance(EquipmentDescription)
    environment: EnvironmentDescription = attrib_instance(EnvironmentDescription)
    segments: PipeSegmentsDescription = attrib_instance(PipeSegmentsDescription)

    # Initial Condition Section
    initial_conditions: InitialConditionsDescription = attrib_instance(
        InitialConditionsDescription
    )

    flow_pattern_model: constants.FlowPatternModel = attrib_enum(
        default=constants.FlowPatternModel.UnitCell
    )
    regime_capturing_mesh_threshold: ScalarDescriptionType = attrib_scalar(
        default=Scalar(0.0, "-")
    )
    wall_friction_tuning_factor: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 1.0, "-")
    )
    interfacial_friction_tuning_factor: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 1.0, "-")
    )

    @wall_friction_tuning_factor.validator
    @interfacial_friction_tuning_factor.validator
    def _validate_friction_tuning_factor(
        self,
        attribute: "attr.Attribute[ScalarDescriptionType]",
        value: ScalarDescriptionType,
    ) -> None:
        _validate_positive_tuning_factor(attribute, value)


@attr.s(slots=True, kw_only=True, auto_attribs=True)
class PressureNodePropertiesDescription(_PressureSourceCommon):
    """
    .. include:: /alfacase_definitions/PressureNodePropertiesDescription.txt
    """


@attr.s(slots=True, kw_only=True, auto_attribs=True)
class MassSourceNodePropertiesDescription(_MassSourceCommon):
    """
    .. include:: /alfacase_definitions/MassSourceNodePropertiesDescription.txt
    """


@attr.s(slots=True, kw_only=True, auto_attribs=True)
class InternalNodePropertiesDescription:
    """
    .. include:: /alfacase_definitions/InternalNodePropertiesDescription.txt
    """

    fluid: str | None = attr.ib(default=None, validator=optional(instance_of(str)))


@attr.s(slots=True, kw_only=True, auto_attribs=True)
class SeparatorNodePropertiesDescription:
    """
    :ivar overall_heat_transfer_coefficient:
        η such that the overall heat transferred to the separator is
            Q = η A (T_amb - T_sep)

    .. include:: /alfacase_definitions/SeparatorNodePropertiesDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_temperature.txt
    .. include:: /alfacase_definitions/list_of_unit_for_heat_transfer_coefficient.txt
    .. include:: /alfacase_definitions/list_of_unit_for_volume_fraction.txt
    """

    environment_temperature: ScalarDescriptionType = attrib_scalar(
        default=Scalar(25.0, "degC")
    )
    geometry: constants.SeparatorGeometryType = attrib_enum(
        default=constants.SeparatorGeometryType.VerticalCylinder
    )
    length: ScalarDescriptionType = attrib_scalar(default=Scalar(1.0, "m"))
    overall_heat_transfer_coefficient: ScalarDescriptionType = attrib_scalar(
        default=Scalar(0.0, "W/m2.K")
    )
    diameter: ScalarDescriptionType = attrib_scalar(
        default=Scalar("diameter", 1.0, "m")
    )
    nozzles: dict[str, ScalarDescriptionType] = attr.ib(
        default=attr.Factory(dict), validator=dict_with_scalar
    )
    initial_phase_volume_fractions: dict[str, ScalarDescriptionType] = attr.ib(
        default={
            constants.FLUID_GAS: Scalar("volume fraction", 0.5, "-"),
            constants.FLUID_OIL: Scalar("volume fraction", 0.5, "-"),
        }
    )
    gas_separation_efficiency: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 1.0, "-")
    )
    liquid_separation_efficiency: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 1.0, "-")
    )

    @diameter.validator
    def _validate_diameter(self, attribute, value):
        assert (
            isinstance(value, ScalarDescriptionType)
            and value.GetCategory() == "diameter"
        ), "Invalid diameter"

    @length.validator
    def _validate_length(self, attribute, value):
        assert isinstance(value, Scalar) and value.GetCategory() == "length", (
            "Invalid length"
        )

    @gas_separation_efficiency.validator
    def _validate_gas_separation_efficiency(self, attribute, value):
        assert isinstance(value, Scalar) and 0.6 <= value.GetValue("-") <= 1.0

    @liquid_separation_efficiency.validator
    def _validate_liquid_separation_efficiency(self, attribute, value):
        assert isinstance(value, Scalar) and 0.6 <= value.GetValue("-") <= 1.0


@attr.s(slots=True, kw_only=True, auto_attribs=True)
class ControllerInputSignalPropertiesDescription:
    """
    :ivar target_variable:
        Measured variable target of controller setpoint
    :ivar unit:
        Measuring unit of target variable
    :ivar input_trend_name:
        Name of input trend where target variable is measured

    .. include:: /alfacase_definitions/ControllerInputSignalPropertiesDescription.txt
    """

    target_variable: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )
    input_trend_name: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )
    unit: str | None = attr.ib(default=None, validator=optional(instance_of(str)))


@attr.s(slots=True, kw_only=True, auto_attribs=True)
class ControllerOutputSignalPropertiesDescription:
    """
    :ivar controlled_property:
        Property under control to make target variable reach setpoint
    :ivar unit:
        Measuring unit of controlled property
    :ivar network_element_name:
        Name of network element that has controlled property
    :ivar min_value:
        Minimum value of output signal
    :ivar max_value:
        Maximum value of output signal
    :ivar max_rate_of_change:
        Maximum rate of change of output signal

    .. include:: /alfacase_definitions/ControllerOutputSignalPropertiesDescription.txt
    """

    controlled_property: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )
    unit: str | None = attr.ib(default=None, validator=optional(instance_of(str)))
    network_element_name: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )
    min_value: FloatDescriptionType = attr.ib(default=-1.0e50)
    max_value: FloatDescriptionType = attr.ib(default=1.0e50)
    max_rate_of_change: FloatDescriptionType = attr.ib(
        default=1.0e50,
    )

    @max_rate_of_change.validator
    def _validate_max_rate_of_change(self, attribute, value):
        assert isinstance(value, float) and value >= 0.0


@attr.s(slots=True, kw_only=True, auto_attribs=True)
class ControllerNodePropertiesDescription:
    """
    :ivar type:
        Type of controlling model
    :ivar gain:
        Proportional constant of PID controller
    :ivar setpoint:
        Target value for input signal
    :ivar integral_time:
        Integral constant of PID controller
    :ivar derivative_time:
        Derivative constant of PID controller
    :ivar input_signal_properties:
        Properties of input signal
    :ivar output_signal_properties:
        Properties of output signal

    .. include:: /alfacase_definitions/ControllerNodePropertiesDescription.txt
    """

    type: constants.ControllerType = attrib_enum(default=constants.ControllerType.PID)
    gain: FloatDescriptionType = attr.ib(
        default=1e-4,
    )
    setpoint: FloatDescriptionType = attr.ib(
        default=0.0,
    )
    integral_time: ScalarDescriptionType = attrib_scalar(default=Scalar(10, "s"))
    derivative_time: ScalarDescriptionType = attrib_scalar(default=Scalar(1, "s"))

    input_signal_properties: ControllerInputSignalPropertiesDescription = (
        attrib_instance(ControllerInputSignalPropertiesDescription)
    )
    output_signal_properties: ControllerOutputSignalPropertiesDescription = (
        attrib_instance(ControllerOutputSignalPropertiesDescription)
    )

    @integral_time.validator
    def _validate_integral_time(self, attribute, value):
        assert (
            isinstance(value, Scalar)
            and value.GetCategory() == "time"
            and value.GetValue("s") > 0.0
        )

    @derivative_time.validator
    def _validate_derivative_time(self, attribute, value):
        assert (
            isinstance(value, Scalar)
            and value.GetCategory() == "time"
            and value.GetValue("s") >= 0.0
        )


@attr.s(slots=True, kw_only=True, auto_attribs=True)
class NodeDescription:
    """
    .. include:: /alfacase_definitions/NodeDescription.txt
    """

    name: str = attr.ib()
    node_type: constants.NodeCellType = attrib_enum(type_=constants.NodeCellType)
    pvt_model: str | None = attr.ib(default=None, validator=optional(instance_of(str)))
    pressure_properties: PressureNodePropertiesDescription = attrib_instance(
        PressureNodePropertiesDescription
    )
    mass_source_properties: MassSourceNodePropertiesDescription = attrib_instance(
        MassSourceNodePropertiesDescription
    )
    internal_properties: InternalNodePropertiesDescription = attrib_instance(
        InternalNodePropertiesDescription
    )
    separator_properties: SeparatorNodePropertiesDescription = attrib_instance(
        SeparatorNodePropertiesDescription
    )
    controller_properties: ControllerNodePropertiesDescription = attrib_instance(
        ControllerNodePropertiesDescription
    )


@attr.s(frozen=True, slots=True, kw_only=True, auto_attribs=True)
class FormationLayerDescription:
    """
    .. include:: /alfacase_definitions/FormationLayerDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    """

    name: str = attr.ib(validator=instance_of(str))
    start: ScalarDescriptionType = attrib_scalar(category="length")
    material: str | None = attr.ib(default=None, validator=optional(instance_of(str)))


@attr.s(frozen=True, slots=True, kw_only=True, auto_attribs=True)
class FormationDescription:
    """
    .. include:: /alfacase_definitions/FormationDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    """

    reference_y_coordinate: ScalarDescriptionType = attrib_scalar(category="length")
    layers: list[FormationLayerDescription] = attrib_instance_list(
        FormationLayerDescription
    )


@attr.s(frozen=True, slots=True, kw_only=True, auto_attribs=True)
class CasingSectionDescription:
    """
    .. include:: /alfacase_definitions/CasingSectionDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt

    .. include:: /alfacase_definitions/list_of_unit_for_roughness.txt
    """

    name: str = attr.ib(validator=instance_of(str))
    hanger_depth: ScalarDescriptionType = attrib_scalar(category="length")
    settings_depth: ScalarDescriptionType = attrib_scalar(category="length")
    hole_diameter: ScalarDescriptionType = attrib_scalar(category="diameter")
    outer_diameter: ScalarDescriptionType = attrib_scalar(category="diameter")
    inner_diameter: ScalarDescriptionType = attrib_scalar(category="diameter")
    inner_roughness: ScalarDescriptionType = attrib_scalar(category="roughness")
    material: str | None = attr.ib(default=None, validator=optional(instance_of(str)))
    top_of_filler: ScalarDescriptionType = attrib_scalar(category="length")
    filler_material: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )
    material_above_filler: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )

    @hole_diameter.validator
    @outer_diameter.validator
    @inner_diameter.validator
    def _validate_diameter(self, attribute, value):
        assert isinstance(value, Scalar) and value.GetCategory() == "diameter", (
            "Invalid diameter"
        )


@attr.s(frozen=True, slots=True, kw_only=True, auto_attribs=True)
class TubingDescription:
    """
    .. include:: /alfacase_definitions/TubingDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt

    .. include:: /alfacase_definitions/list_of_unit_for_roughness.txt
    """

    name: str = attr.ib(validator=instance_of(str))
    length: ScalarDescriptionType = attrib_scalar(category="length")
    outer_diameter: ScalarDescriptionType = attrib_scalar(category="diameter")
    inner_diameter: ScalarDescriptionType = attrib_scalar(category="diameter")
    inner_roughness: ScalarDescriptionType = attrib_scalar(category="roughness")
    material: str | None = attr.ib(default=None, validator=optional(instance_of(str)))

    @outer_diameter.validator
    @inner_diameter.validator
    def _validate_diameter(self, attribute, value):
        assert isinstance(value, Scalar) and value.GetCategory() == "diameter", (
            "Invalid diameter"
        )


@attr.s(frozen=True, slots=True, kw_only=True, auto_attribs=True)
class PackerDescription:
    """
    .. include:: /alfacase_definitions/PackerDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    """

    name: str = attr.ib(validator=instance_of(str))
    position: ScalarDescriptionType = attrib_scalar(category="length")
    material_above: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )


@attr.s(frozen=True, slots=True, kw_only=True, auto_attribs=True)
class OpenHoleDescription:
    """
    .. include:: /alfacase_definitions/OpenHoleDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt

    .. include:: /alfacase_definitions/list_of_unit_for_roughness.txt
    """

    name: str = attr.ib(validator=instance_of(str))
    length: ScalarDescriptionType = attrib_scalar(category="length")
    diameter: ScalarDescriptionType = attrib_scalar(category="diameter")
    inner_roughness: ScalarDescriptionType = attrib_scalar(category="roughness")

    @diameter.validator
    def _validate_diameter(self, attribute, value):
        assert (
            isinstance(value, ScalarDescriptionType)
            and value.GetCategory() == "diameter"
        ), "Invalid diameter"


@attr.s(frozen=True, slots=True, kw_only=True, auto_attribs=True)
class CasingDescription:
    """
    .. include:: /alfacase_definitions/CasingDescription.txt
    """

    casing_sections: list[CasingSectionDescription] = attrib_instance_list(
        CasingSectionDescription
    )
    tubings: list[TubingDescription] = attrib_instance_list(TubingDescription)
    packers: list[PackerDescription] = attrib_instance_list(PackerDescription)
    open_holes: list[OpenHoleDescription] = attrib_instance_list(OpenHoleDescription)


@attr.s(frozen=True, slots=True, kw_only=True, auto_attribs=True)
class GasLiftValveEquipmentDescription:
    """
    .. include:: /alfacase_definitions/GasLiftValveEquipmentDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dimensionless.txt
    """

    position: ScalarDescriptionType = attrib_scalar(category="length")
    diameter: ScalarDescriptionType = attrib_scalar(category="diameter")
    valve_type: constants.ValveType = attrib_enum(type_=constants.ValveType)
    delta_p_min: ScalarDescriptionType = attrib_scalar(category="pressure")
    discharge_coefficient: ScalarDescriptionType = attrib_scalar(
        category="dimensionless"
    )

    @diameter.validator
    def _validate_diameter(self, attribute, value):
        assert (
            isinstance(value, ScalarDescriptionType)
            and value.GetCategory() == "diameter"
        ), "Invalid diameter"


@attr.s(auto_attribs=True)
class AnnulusEquipmentDescription:
    """
    .. include:: /alfacase_definitions/AnnulusEquipmentDescription.txt
    """

    leaks: dict[str, LeakEquipmentDescription] = attrib_dict_of(
        LeakEquipmentDescription
    )
    gas_lift_valves: dict[str, GasLiftValveEquipmentDescription] = attrib_dict_of(
        GasLiftValveEquipmentDescription
    )


@attr.s(slots=True, kw_only=True, auto_attribs=True)
class AnnulusDescription:
    """
    .. include:: /alfacase_definitions/AnnulusDescription.txt
    """

    has_annulus_flow: bool = attr.ib(validator=instance_of(bool))
    pvt_model: str | None = attr.ib(default=None, validator=optional(instance_of(str)))
    initial_conditions: InitialConditionsDescription = attrib_instance(
        InitialConditionsDescription
    )
    equipment: AnnulusEquipmentDescription = attrib_instance(
        AnnulusEquipmentDescription
    )
    top_node: str = attr.ib(validator=instance_of(str))


@attr.s(slots=True, kw_only=True, auto_attribs=True)
class WellDescription:
    """
    :ivar flow_pattern_model:
        Model used to identify the flow pattern along the well tubing. The annulus, if
        any, uses the same model.
    :ivar regime_capturing_mesh_threshold:
        Mesh threshold used by the regime capturing model. Only used when
        ``flow_pattern_model`` is ``FlowPatternModel.RegimeCapturing``.
    :ivar wall_friction_tuning_factor:
        Multiplier applied to the wall friction factors of the well.
        Must be positive. Defaults to 1.0 (no change).
    :ivar interfacial_friction_tuning_factor:
        Multiplier applied to the interfacial friction factors of the well.
        Must be positive. Defaults to 1.0 (no change).

    .. include:: /alfacase_definitions/WellDescription.txt
    """

    name: str = attr.ib(validator=instance_of(str))
    pvt_model: str | None = attr.ib(default=None, validator=optional(instance_of(str)))
    stagnant_fluid: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )
    profile: ProfileDescription = attrib_instance(ProfileDescription)
    casing: CasingDescription = attrib_instance(CasingDescription)
    annulus: AnnulusDescription = attrib_instance(AnnulusDescription)
    formation: FormationDescription = attrib_instance(FormationDescription)
    top_node: str = attr.ib(validator=instance_of(str))
    bottom_node: str = attr.ib(validator=instance_of(str))
    environment: EnvironmentDescription = attrib_instance(EnvironmentDescription)
    initial_conditions: InitialConditionsDescription = attrib_instance(
        InitialConditionsDescription
    )
    equipment: EquipmentDescription = attrib_instance(EquipmentDescription)
    flow_pattern_model: constants.FlowPatternModel = attrib_enum(
        default=constants.FlowPatternModel.UnitCell
    )
    regime_capturing_mesh_threshold: ScalarDescriptionType = attrib_scalar(
        default=Scalar(0.0, "-")
    )
    wall_friction_tuning_factor: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 1.0, "-")
    )
    interfacial_friction_tuning_factor: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 1.0, "-")
    )

    @wall_friction_tuning_factor.validator
    @interfacial_friction_tuning_factor.validator
    def _validate_friction_tuning_factor(
        self,
        attribute: "attr.Attribute[ScalarDescriptionType]",
        value: ScalarDescriptionType,
    ) -> None:
        _validate_positive_tuning_factor(attribute, value)


@attr.s(frozen=True, slots=True, kw_only=True, auto_attribs=True)
class MaterialDescription:
    """
    .. include:: /alfacase_definitions/MaterialDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_density.txt
    .. include:: /alfacase_definitions/list_of_unit_for_thermal_conductivity.txt
    .. include:: /alfacase_definitions/list_of_unit_for_specific_heat_capacity.txt
    .. include:: /alfacase_definitions/list_of_unit_for_emissivity.txt
    .. include:: /alfacase_definitions/list_of_unit_for_volumetric_thermal_expansion.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dynamic_viscosity.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dimensionless.txt
    .. include:: /alfacase_definitions/list_of_unit_for_per_length.txt
    """

    name: str = attr.ib(validator=instance_of(str))
    material_type: constants.MaterialType = attrib_enum(
        default=constants.MaterialType.Solid
    )
    density: ScalarDescriptionType = attrib_scalar(default=Scalar(1, "kg/m3"))
    thermal_conductivity: ScalarDescriptionType = attrib_scalar(
        default=Scalar(0, "W/m.degC")
    )
    heat_capacity: ScalarDescriptionType = attrib_scalar(default=Scalar(0, "J/kg.degC"))
    inner_emissivity: ScalarDescriptionType = attrib_scalar(
        default=Scalar("emissivity", 0, "-")
    )
    outer_emissivity: ScalarDescriptionType = attrib_scalar(
        default=Scalar("emissivity", 0, "-")
    )
    expansion: ScalarDescriptionType = attrib_scalar(default=Scalar(0, "1/K"))
    viscosity: ScalarDescriptionType = attrib_scalar(default=Scalar(0, "cP"))
    initial_porosity: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 0.0, "-")
    )
    compaction_coefficient: ScalarDescriptionType = attrib_scalar(
        default=Scalar("per length", 0.0, "1/m")
    )
    pore_fluid_material: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )

    def as_dict(self) -> Mapping[str, Any | ValueAndUnit]:
        """
        Helper function that returns a dict with all information needed to create a Material.

        This method doesn't return an attr.asdict directly because a SubjectList doesn't accept a
        Scalar object when using the `New()` method, only tuples with value and unit.
        """
        return {
            key: value if not isinstance(value, Scalar) else value.GetValueAndUnit()
            for key, value in attr.asdict(self).items()
        }


@attr.s(auto_attribs=True)
class WallLayerDescription:
    """
    Defines one of the wall layers around a pipe.

    :ivar thickness:
    :ivar material_name:
    :ivar has_annulus_flow:

    .. include:: /alfacase_definitions/WallLayerDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_length.txt
    """

    thickness: ScalarDescriptionType = attr.ib(validator=instance_of(Scalar))
    material_name: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )
    has_annulus_flow: bool = attr.ib(default=False, validator=instance_of(bool))


@attr.s(auto_attribs=True)
class WallDescription:
    """
    .. include:: /alfacase_definitions/WallDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_roughness.txt
    """

    name: str = attr.ib(validator=instance_of(str))
    inner_roughness: ScalarDescriptionType = attrib_scalar(
        default=Scalar("roughness", 0, "m")
    )
    wall_layer_container: list[WallLayerDescription] = attrib_instance_list(
        WallLayerDescription
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class PvtModelCorrelationDescription:
    """
    :ivar oil_density_std:
        default: Scalar(850.0, "kg/m3")

    :ivar gas_density_std:
        default: Scalar(0.9, "kg/m3")

    :ivar rs_sat:
        default: Scalar(150.0, "sm3/sm3")

    :ivar pvt_correlation_package:
        default: `CorrelationPackage.Standing`

    :ivar h2s_mol_frac:
        default: Scalar(0.000001, "-")

    :ivar co2_mol_frac:
        default: Scalar(0.999999, "-")

    :ivar oil_viscosity:
        default: `CorrelationsOilViscosity.Egbogah`

    :ivar gas_viscosity:
        default: `CorrelationsGasViscosity.LeeGonzalezEakin`

    :ivar surface_tension:
        default: `CorrelationsSurfaceTension.BakerSwerdloff`

    .. include:: /alfacase_definitions/PvtModelCorrelationDescription.txt


    .. rubric:: Examples

    .. tab:: CaseDescription

        .. code-block:: python

            PvtModelCorrelationDescription(
                default_model="PVT1",
            )

    .. tab:: Schema

        .. code-block:: yaml

            some_value:
                some_other_value: fooo

    .. include:: /alfacase_definitions/list_of_unit_for_density.txt
    .. include:: /alfacase_definitions/list_of_unit_for_standard_volume_per_standard_volume.txt
    """

    oil_density_std: ScalarDescriptionType = attrib_scalar(
        default=Scalar(850.0, "kg/m3")
    )
    gas_density_std: ScalarDescriptionType = attrib_scalar(default=Scalar(0.9, "kg/m3"))
    rs_sat: ScalarDescriptionType = attrib_scalar(default=Scalar(150.0, "sm3/sm3"))
    pvt_correlation_package: constants.CorrelationPackage = attrib_enum(
        default=constants.CorrelationPackage.Standing
    )
    h2s_mol_frac: ScalarDescriptionType = attrib_scalar(default=Scalar(0, "-"))
    co2_mol_frac: ScalarDescriptionType = attrib_scalar(default=Scalar(0, "-"))
    oil_viscosity: constants.CorrelationsOilViscosity = attrib_enum(
        default=constants.CorrelationsOilViscosity.Egbogah
    )
    gas_viscosity: constants.CorrelationsGasViscosity = attrib_enum(
        default=constants.CorrelationsGasViscosity.LeeGonzalezEakin
    )
    surface_tension: constants.CorrelationsSurfaceTension = attrib_enum(
        default=constants.CorrelationsSurfaceTension.BakerSwerdloff
    )


@attr.s(frozen=True, slots=True, auto_attribs=True)
class PvtModelConstantPropertiesDescription:
    """
    :ivar gas_density:
        default: Scalar(1.0, "kg/m3")

    :ivar oil_density:
        default: Scalar(1000.0, "kg/m3")

    :ivar water_density:
        default: Scalar(1000.0, "kg/m3")

    :ivar gas_viscosity:
        default: Scalar(5e-6, "Pa.s")

    :ivar oil_viscosity:
        default: Scalar(5e-2, "Pa.s")

    :ivar water_viscosity:
        default: Scalar(5e-2, "Pa.s")

    :ivar gas_specific_heat:
        default: Scalar(1010.0, "J/kg.K")

    :ivar oil_specific_heat:
        default: Scalar(4181.3, "J/kg.K")

    :ivar water_specific_heat:
        default: Scalar(4181.3, "J/kg.K")

    :ivar gas_thermal_conductivity:
        default: Scalar(2.4e-2, "W/m.K")

    :ivar oil_thermal_conductivity:
        default: Scalar(5.91e-1, "W/m.K")

    :ivar water_thermal_conductivity:
        default: Scalar(5.91e-1, "W/m.K")

    :ivar gas_oil_surface_tension:
        default: Scalar(7.197e-2, "N/m")

    :ivar gas_water_surface_tension:
        default: Scalar(7.197e-2, "N/m")

    :ivar oil_water_surface_tension:
        default: Scalar(7.197e-2, "N/m")

    :ivar gas_specific_enthalpy:
        default: Scalar(2.260e6, "J/kg")

    :ivar oil_specific_enthalpy:
        default: Scalar(104.86e3, "J/kg")

    .. include:: /alfacase_definitions/PvtModelConstantPropertiesDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_density.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dynamic_viscosity.txt
    .. include:: /alfacase_definitions/list_of_unit_for_specific_heat_capacity.txt
    .. include:: /alfacase_definitions/list_of_unit_for_thermal_conductivity.txt
    .. include:: /alfacase_definitions/list_of_unit_for_force_per_length.txt
    .. include:: /alfacase_definitions/list_of_unit_for_specific_energy.txt
    """

    gas_density: ScalarDescriptionType = attrib_scalar(default=Scalar(1.0, "kg/m3"))
    oil_density: ScalarDescriptionType = attrib_scalar(default=Scalar(1000.0, "kg/m3"))
    water_density: ScalarDescriptionType = attrib_scalar(
        default=Scalar(1000.0, "kg/m3")
    )
    gas_viscosity: ScalarDescriptionType = attrib_scalar(default=Scalar(5e-6, "Pa.s"))
    oil_viscosity: ScalarDescriptionType = attrib_scalar(default=Scalar(5e-2, "Pa.s"))
    water_viscosity: ScalarDescriptionType = attrib_scalar(default=Scalar(5e-2, "Pa.s"))
    gas_specific_heat: ScalarDescriptionType = attrib_scalar(
        default=Scalar(1010.0, "J/kg.K")
    )
    oil_specific_heat: ScalarDescriptionType = attrib_scalar(
        default=Scalar(4181.3, "J/kg.K")
    )
    water_specific_heat: ScalarDescriptionType = attrib_scalar(
        default=Scalar(4181.3, "J/kg.K")
    )
    gas_thermal_conductivity: ScalarDescriptionType = attrib_scalar(
        default=Scalar(2.4e-2, "W/m.K")
    )
    oil_thermal_conductivity: ScalarDescriptionType = attrib_scalar(
        default=Scalar(5.91e-1, "W/m.K")
    )
    water_thermal_conductivity: ScalarDescriptionType = attrib_scalar(
        default=Scalar(5.91e-1, "W/m.K")
    )
    gas_oil_surface_tension: ScalarDescriptionType = attrib_scalar(
        default=Scalar(7.197e-2, "N/m")
    )
    gas_water_surface_tension: ScalarDescriptionType = attrib_scalar(
        default=Scalar(7.197e-2, "N/m")
    )
    oil_water_surface_tension: ScalarDescriptionType = attrib_scalar(
        default=Scalar(7.197e-2, "N/m")
    )
    gas_specific_enthalpy: ScalarDescriptionType = attrib_scalar(
        default=Scalar(2.260e6, "J/kg")
    )
    oil_specific_enthalpy: ScalarDescriptionType = attrib_scalar(
        default=Scalar(104.86e3, "J/kg")
    )

    has_water: bool = attr.ib(default=False)


@attr.s(frozen=True, slots=True, auto_attribs=True)
class HeavyComponentDescription:
    """
    .. include:: /alfacase_definitions/HeavyComponentDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_density.txt
    .. include:: /alfacase_definitions/list_of_unit_for_mass_per_mol.txt
    """

    name: str = attr.ib(validator=instance_of(str))
    scn: int = attr.ib(validator=instance_of(int), converter=int)
    MW: ScalarDescriptionType = attrib_scalar(default=Scalar(0, "kg/mol"))
    rho: ScalarDescriptionType = attrib_scalar(default=Scalar(0, "kg/m3"))


@attr.s(frozen=True, slots=True, auto_attribs=True)
class LightComponentDescription:
    """
    .. include:: /alfacase_definitions/LightComponentDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_density.txt
    .. include:: /alfacase_definitions/list_of_unit_for_mass_per_mol.txt
    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    .. include:: /alfacase_definitions/list_of_unit_for_temperature.txt
    .. include:: /alfacase_definitions/list_of_unit_for_molar_volume.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dimensionless.txt
    """

    name: str = attr.ib(validator=instance_of(str))
    Pc: ScalarDescriptionType = attrib_scalar(default=Scalar("pressure", 0, "Pa"))
    Tc: ScalarDescriptionType = attrib_scalar(default=Scalar("temperature", 0, "K"))
    Vc: ScalarDescriptionType = attrib_scalar(
        default=Scalar("molar volume", 0, "m3/mol")
    )
    omega: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 0, "-")
    )
    MW: ScalarDescriptionType = attrib_scalar(
        default=Scalar("mass per mol", 0, "kg/mol")
    )
    Tb: ScalarDescriptionType = attrib_scalar(default=Scalar("temperature", 0, "K"))
    Parachor: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 0, "-")
    )
    Cp_0: ScalarDescriptionType = attrib_scalar(default=Scalar("dimensionless", 0, "-"))
    Cp_1: ScalarDescriptionType = attrib_scalar(default=Scalar("dimensionless", 0, "-"))
    Cp_2: ScalarDescriptionType = attrib_scalar(default=Scalar("dimensionless", 0, "-"))
    Cp_3: ScalarDescriptionType = attrib_scalar(default=Scalar("dimensionless", 0, "-"))
    Cp_4: ScalarDescriptionType = attrib_scalar(default=Scalar("dimensionless", 0, "-"))


@attr.s(slots=True, auto_attribs=True)
class PvtModelCompositionalDescription:
    """

    :ivar equation_of_state_type:
        default: EquationOfStateType.PengRobinson

    :ivar surface_tension_model_type:
        default: SurfaceTensionType.Weinaugkatz

    :ivar viscosity_model:
        default: PVTCompositionalViscosityModel.CorrespondingStatesPrinciple

    :ivar heavy_components:
        default: []

    :ivar light_components:
        default: []

    :ivar fluids:
        default: {}


    .. include:: /alfacase_definitions/PvtModelCompositionalDescription.txt


    """

    equation_of_state_type: constants.EquationOfStateType = attrib_enum(
        default=constants.EquationOfStateType.PengRobinson
    )
    surface_tension_model_type: constants.SurfaceTensionType = attrib_enum(
        default=constants.SurfaceTensionType.Weinaugkatz
    )
    viscosity_model: constants.PVTCompositionalViscosityModel = attrib_enum(
        default=constants.PVTCompositionalViscosityModel.CorrespondingStatesPrinciple
    )
    heavy_components: list[HeavyComponentDescription] = attrib_instance_list(
        HeavyComponentDescription
    )
    light_components: list[LightComponentDescription] = attrib_instance_list(
        LightComponentDescription
    )
    fluids: dict[str, CompositionalFluidDescription] = attrib_dict_of(
        CompositionalFluidDescription
    )


@attr.s(slots=True, auto_attribs=True)
class PvtModelCombinedDescription:
    """
    :ivar reference_pvt_model:
        PVT model that will be used to calculate reference values such as properties
        at standard conditions.

    :ivar fluids:
        default: {}

    .. include:: /alfacase_definitions/PvtModelCombinedDescription.txt


    """

    reference_pvt_model: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )
    fluids: dict[str, CombinedFluidDescription] = attrib_dict_of(
        CombinedFluidDescription
    )


@attr.s(slots=True, eq=False, auto_attribs=True)
class PvtModelPtTableParametersDescription:
    """
    :ivar pressure_values:
        Array like of sorted pressure values (m number of entries). [Pa]

    :ivar temperature_values:
        Array like of sorted temperature values (n number of entries). [K]

    :ivar table_variables:
        List of array like values for each property such as densities, specific heats,
        enthalpies, etc.

    :ivar variable_names:
        List of property names

    .. include:: /alfacase_definitions/list_of_unit_for_temperature.txt
    .. include:: /alfacase_definitions/list_of_unit_for_density.txt
    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    .. include:: /alfacase_definitions/list_of_unit_for_standard_volume_per_standard_volume.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dimensionless.txt
    """

    pressure_values: Numpy1DArray = attr.ib(
        validator=numpy_array_validator(dimension=1), repr=collapse_array_repr
    )
    temperature_values: Numpy1DArray = attr.ib(
        validator=numpy_array_validator(dimension=1), repr=collapse_array_repr
    )
    table_variables: list[Numpy1DArray] = attr.ib(
        validator=numpy_array_validator(dimension=1, is_list=True),
        repr=collapse_array_repr,
    )
    variable_names: list[str] = attr.ib(validator=list_of_strings)

    pressure_std: ScalarDescriptionType | None = attrib_scalar(
        default=Scalar(1, "bar"), is_optional=True
    )
    temperature_std: ScalarDescriptionType | None = attrib_scalar(
        default=Scalar(15, "degC"), is_optional=True
    )

    gas_density_std: ScalarDescriptionType | None = attrib_scalar(
        default=Scalar(1, "kg/m3"), is_optional=True
    )
    oil_density_std: ScalarDescriptionType | None = attrib_scalar(
        default=Scalar(800, "kg/m3"), is_optional=True
    )
    water_density_std: ScalarDescriptionType | None = attrib_scalar(
        default=Scalar(1000, "kg/m3"), is_optional=True
    )

    gas_oil_ratio: ScalarDescriptionType | None = attrib_scalar(
        default=Scalar(0, "sm3/sm3"), is_optional=True
    )  # GOR
    gas_liquid_ratio: ScalarDescriptionType | None = attrib_scalar(
        default=Scalar(0, "sm3/sm3"), is_optional=True
    )  # GLR
    water_cut: ScalarDescriptionType | None = attrib_scalar(
        default=Scalar(0, "-"), is_optional=True
    )  # WC
    total_water_fraction: ScalarDescriptionType | None = attrib_scalar(
        default=Scalar(0, "-"), is_optional=True
    )

    label: str | None = attr.ib(default=None, validator=optional(instance_of(str)))
    number_of_phases: int = attr.ib(default=2, validator=instance_of(int))
    warn_when_outside: bool = attr.ib(default=True, validator=instance_of(bool))

    def __attrs_post_init__(self):
        """
        Fix standard properties that have not been set in .TAB files.

        Some pvt tables do not set water related properties if it is a two-phase
        table.

        PVT Sim always set water related properties to np.nan.
        Multiflash sometimes does not write the water related keyword.

        """
        if self.pressure_std is None:
            self.pressure_std = Scalar(np.nan, "bar")
        if self.temperature_std is None:
            self.temperature_std = Scalar(np.nan, "degC")
        if self.gas_density_std is None:
            self.gas_density_std = Scalar(np.nan, "kg/m3")
        if self.oil_density_std is None:
            self.oil_density_std = Scalar(np.nan, "kg/m3")
        if self.water_density_std is None:
            self.water_density_std = Scalar(np.nan, "kg/m3")
        if self.gas_oil_ratio is None:
            self.gas_oil_ratio = Scalar(np.nan, "sm3/sm3")
        if self.gas_liquid_ratio is None:
            self.gas_liquid_ratio = Scalar(np.nan, "sm3/sm3")
        if self.water_cut is None:
            self.water_cut = Scalar(np.nan, "-")
        if self.total_water_fraction is None:
            self.total_water_fraction = Scalar(np.nan, "-")

    @property
    def pressure_unit(self):
        return "Pa"

    @property
    def temperature_unit(self):
        return "K"

    @staticmethod
    def create_constant(
        rho_g_ref=1.0,
        rho_l_ref=1000.0,
        rho_w_ref=1000.0,
        rho_s_ref=2500.0,
        mu_g_ref=5e-6,
        mu_l_ref=5e-2,
        mu_w_ref=5e-2,
        s_ref=7.197e-2,
        ideal_gas=True,
        cp_g_ref=1010.0,
        cp_l_ref=4181.3,
        cp_w_ref=4181.3,
        h_l_ref=104.86e3,
        h_lg_ref=2.260e6,
        k_g_ref=2.4e-2,
        k_l_ref=5.91e-1,
        k_w_ref=5.91e-1,
        s_gw_ref=7.197e-2,
        s_lw_ref=7.197e-2,
        has_water=False,
    ):
        """
        Returns parameters that can be used to create a very simple constant and isothermal PVT
        table.
        Used by PvtTable to build it's default table if no parameter is passed.
        """
        r = 286.9  # Air individual gas constant [J/kg K]

        def ideal_gas_density_model(p, t):
            """
            :param p: pressure in Pa
            :param t: temperature in K
            """
            return p / (r * t)

        def ideal_gas_density_derivative_respect_pressure_const_temperature(p, t):
            return 1 / (r * t)

        def ideal_gas_density_derivative_respect_temperature_const_pressure(p, t):
            return -p / (r * t**2)

        def constant_gas_density_model(p, t):
            return rho_g_ref + 0 * p

        def constant_gas_density_derivative_respect_pressure_const_temperature(p, t):
            return 0 * p

        def constant_gas_density_derivative_respect_temperature_const_pressure(p, t):
            return 0 * p

        def oil_density_model(p, t):
            return rho_l_ref + 0 * p

        def oil_density_derivative_respect_pressure_const_temperature(p, t):
            return 0 * p

        def oil_density_derivative_respect_temperature_const_pressure(p, t):
            return 0 * p

        def oil_viscosity_model(p, t):
            return mu_l_ref + p * 0

        def water_constant_density_model(p, t):
            return rho_w_ref + 0 * p

        def water_density_derivative_respect_pressure_const_temperature(p, t):
            return 0 * p

        def water_density_derivative_respect_temperature_const_pressure(p, t):
            return 0 * p

        def water_viscosity_model(p, t):
            return mu_w_ref + p * 0

        def gas_viscosity_model(p, t):
            return mu_g_ref + p * 0

        def surface_tension_model(p, t):
            return s_ref + p * 0

        def gas_mass_fraction_model(p, t):
            return 0 * p

        def water_mass_fraction_model(p, t):
            return 0 * p

        def oil_specific_heat_model(p, t):
            return cp_l_ref + p * 0

        def water_specific_heat_model(p, t):
            return cp_w_ref + p * 0

        def gas_specific_heat_model(p, t):
            return cp_g_ref + p * 0

        def oil_specific_enthalpy_model(p, t):
            return cp_l_ref * t + p / rho_l_ref

        def water_specific_enthalpy_model(p, t):
            return cp_w_ref * t + p / rho_w_ref

        def gas_specific_enthalpy_model(p, t):
            return cp_g_ref * t + h_lg_ref + h_l_ref

        def oil_thermal_conductivity_model(p, t):
            return k_l_ref + p * 0

        def water_thermal_conductivity_model(p, t):
            return k_w_ref + p * 0

        def gas_thermal_conductivity_model(p, t):
            return k_g_ref + p * 0

        def gas_water_surface_tension_model(p, t):
            return s_gw_ref + p * 0

        def oil_water_surface_tension_model(p, t):
            return s_lw_ref + p * 0

        pressure_values = np.linspace(0.5, 1e10, 4)  # Pa (1e-5 to 1e5 in bar)
        temperature_values = np.linspace(250, 500, 30)  # K

        t, p = np.meshgrid(temperature_values, pressure_values)

        if ideal_gas:
            data = [
                ideal_gas_density_model(p, t).flatten(),
                ideal_gas_density_derivative_respect_pressure_const_temperature(
                    p, t
                ).flatten(),
                ideal_gas_density_derivative_respect_temperature_const_pressure(
                    p, t
                ).flatten(),
            ]
        else:
            data = [
                constant_gas_density_model(p, t).flatten(),
                constant_gas_density_derivative_respect_pressure_const_temperature(
                    p, t
                ).flatten(),
                constant_gas_density_derivative_respect_temperature_const_pressure(
                    p, t
                ).flatten(),
            ]

        data += [
            oil_density_model(p, t).flatten(),
            oil_density_derivative_respect_pressure_const_temperature(p, t).flatten(),
            oil_density_derivative_respect_temperature_const_pressure(p, t).flatten(),
            gas_viscosity_model(p, t).flatten(),
            oil_viscosity_model(p, t).flatten(),
            surface_tension_model(p, t).flatten(),
            gas_mass_fraction_model(p, t).flatten(),
            gas_specific_heat_model(p, t).flatten(),
            oil_specific_heat_model(p, t).flatten(),
            gas_specific_enthalpy_model(p, t).flatten(),
            oil_specific_enthalpy_model(p, t).flatten(),
            gas_thermal_conductivity_model(p, t).flatten(),
            oil_thermal_conductivity_model(p, t).flatten(),
        ]

        names = [
            "gas density",
            "gas density derivative pressure, constant temperature",
            "gas density derivative temperature, constant pressure",
            "oil density",
            "oil density derivative pressure, constant temperature",
            "oil density derivative temperature, constant pressure",
            "gas viscosity",
            "oil viscosity",
            "gas-oil surface tension",
            "gas mass fraction",
            "gas specific heat",
            "oil specific heat",
            "gas specific enthalpy",
            "oil specific enthalpy",
            "gas thermal conductivity",
            "oil thermal conductivity",
        ]

        if has_water:
            data += [
                water_constant_density_model(p, t).flatten(),
                water_density_derivative_respect_pressure_const_temperature(
                    p, t
                ).flatten(),
                water_density_derivative_respect_temperature_const_pressure(
                    p, t
                ).flatten(),
                water_viscosity_model(p, t).flatten(),
                water_mass_fraction_model(p, t).flatten(),
                water_specific_heat_model(p, t).flatten(),
                water_specific_enthalpy_model(p, t).flatten(),
                water_thermal_conductivity_model(p, t).flatten(),
                gas_water_surface_tension_model(p, t).flatten(),
                oil_water_surface_tension_model(p, t).flatten(),
            ]

            names += [
                "water density",
                "water density derivative pressure, constant temperature",
                "water density derivative temperature, constant pressure",
                "water viscosity",
                "water mass fraction",
                "water specific heat",
                "water specific enthalpy",
                "water thermal conductivity",
                "gas_water_surface_tension",
                "oil_water_surface_tension",
            ]

        return PvtModelPtTableParametersDescription(
            pressure_values=pressure_values,
            temperature_values=temperature_values,
            table_variables=data,
            variable_names=names,
            pressure_std=Scalar(1e5, "Pa"),
            temperature_std=Scalar(15, "degC"),
            gas_density_std=Scalar(rho_g_ref, "kg/m3"),
            oil_density_std=Scalar(rho_l_ref, "kg/m3"),
            water_density_std=Scalar(rho_w_ref, "kg/m3"),
            gas_oil_ratio=Scalar(0, "sm3/sm3"),
            gas_liquid_ratio=Scalar(0, "sm3/sm3"),
            water_cut=Scalar(0, "-"),
            total_water_fraction=Scalar(0, "-"),
            number_of_phases=3 if has_water else 2,
        )

    @staticmethod
    def create_empty():
        """
        Creates a dummy (empty) PVT Table parameters with no valid data.
        """
        return PvtModelPtTableParametersDescription(
            pressure_values=np.array([0.0]),
            temperature_values=np.array([0.0]),
            table_variables=[],
            variable_names=[],
            number_of_phases=-1,
        )

    def __eq__(self, other):
        """
        Need to re-implement the equality operator because ndarrays don't support equality, so the attr's generated
        __eq__ function does not work.
        """
        if type(self) is not type(other):
            return False

        if len(self.table_variables) != len(other.table_variables):
            return False

        for array1, array2 in zip(self.table_variables, other.table_variables):
            if not np.array_equal(array1, array2):
                return False

        return (
            (self.pressure_values == other.pressure_values).all()
            and (self.temperature_values == other.temperature_values).all()
            and self.variable_names == other.variable_names
            and self.pressure_std == other.pressure_std
            and self.temperature_std == other.temperature_std
            and self.number_of_phases == other.number_of_phases
        )


@attr.s(slots=True, eq=False, auto_attribs=True)
class PvtModelPhTableParametersDescription:
    """
    :ivar pressure_values:
        Array like of sorted pressure values (m number of entries). [Pa]

    :ivar enthalpy_values:
        Array like of sorted enthalpy values (n number of entries). [J/Kg]

    :ivar table_variables:
        List of array like values for each property such as densities, specific heats,
        enthalpies, etc.

    :ivar variable_names:
        List of property names

    .. include:: /alfacase_definitions/list_of_unit_for_temperature.txt
    .. include:: /alfacase_definitions/list_of_unit_for_density.txt
    .. include:: /alfacase_definitions/list_of_unit_for_pressure.txt
    .. include:: /alfacase_definitions/list_of_unit_for_standard_volume_per_standard_volume.txt
    .. include:: /alfacase_definitions/list_of_unit_for_dimensionless.txt
    """

    pressure_values: Numpy1DArray = attr.ib(
        validator=numpy_array_validator(dimension=1), repr=collapse_array_repr
    )
    enthalpy_values: Numpy1DArray = attr.ib(
        validator=numpy_array_validator(dimension=1), repr=collapse_array_repr
    )
    table_variables: list[Numpy1DArray] = attr.ib(
        validator=numpy_array_validator(dimension=1, is_list=True),
        repr=collapse_array_repr,
    )
    variable_names: list[str] = attr.ib(validator=list_of_strings)

    pressure_std: Scalar | None = attrib_scalar(
        default=Scalar(1, "bar"), is_optional=True
    )
    temperature_std: Scalar | None = attrib_scalar(
        default=Scalar(15, "degC"), is_optional=True
    )

    gas_density_std: Scalar | None = attrib_scalar(
        default=Scalar(1, "kg/m3"), is_optional=True
    )
    oil_density_std: Scalar | None = attrib_scalar(
        default=Scalar(800, "kg/m3"), is_optional=True
    )
    water_density_std: Scalar | None = attrib_scalar(
        default=Scalar(1000, "kg/m3"), is_optional=True
    )

    gas_oil_ratio: Scalar | None = attrib_scalar(
        default=Scalar(0, "sm3/sm3"), is_optional=True
    )  # GOR
    gas_liquid_ratio: Scalar | None = attrib_scalar(
        default=Scalar(0, "sm3/sm3"), is_optional=True
    )  # GLR
    water_cut: Scalar | None = attrib_scalar(
        default=Scalar(0, "-"), is_optional=True
    )  # WC
    total_water_fraction: Scalar | None = attrib_scalar(
        default=Scalar(0, "-"), is_optional=True
    )

    label: str | None = attr.ib(default=None, validator=optional(instance_of(str)))
    number_of_phases: int = attr.ib(default=2, validator=instance_of(int))
    warn_when_outside: bool = attr.ib(default=True, validator=instance_of(bool))

    def __attrs_post_init__(self):
        """
        Fix standard properties that have not been set in .TAB files.

        Some pvt tables do not set water related properties if it is a two-phase
        table.

        PVT Sim always set water related properties to np.nan.
        Multiflash sometimes does not write the water related keyword.

        """
        if self.pressure_std is None:
            self.pressure_std = Scalar(np.nan, "bar")
        if self.temperature_std is None:
            self.temperature_std = Scalar(np.nan, "degC")
        if self.gas_density_std is None:
            self.gas_density_std = Scalar(np.nan, "kg/m3")
        if self.oil_density_std is None:
            self.oil_density_std = Scalar(np.nan, "kg/m3")
        if self.water_density_std is None:
            self.water_density_std = Scalar(np.nan, "kg/m3")
        if self.gas_oil_ratio is None:
            self.gas_oil_ratio = Scalar(np.nan, "sm3/sm3")
        if self.gas_liquid_ratio is None:
            self.gas_liquid_ratio = Scalar(np.nan, "sm3/sm3")
        if self.water_cut is None:
            self.water_cut = Scalar(np.nan, "-")
        if self.total_water_fraction is None:
            self.total_water_fraction = Scalar(np.nan, "-")

    @property
    def pressure_unit(self):
        return "Pa"

    @property
    def enthalpy_unit(self):
        return "J/kg"

    @staticmethod
    def create_constant(
        rho_g_ref=1.0,
        rho_l_ref=1000.0,
        rho_w_ref=1000.0,
        rho_s_ref=2500.0,
        mu_g_ref=5e-6,
        mu_l_ref=5e-2,
        mu_w_ref=5e-2,
        s_ref=7.197e-2,
        ideal_gas=True,
        cp_g_ref=1010.0,
        cp_l_ref=4181.3,
        cp_w_ref=4181.3,
        h_l_ref=104.86e3,
        k_g_ref=2.4e-2,
        k_l_ref=5.91e-1,
        k_w_ref=5.91e-1,
        s_gw_ref=7.197e-2,
        s_lw_ref=7.197e-2,
        has_water=False,
    ):
        """
        Returns parameters that can be used to create a very simple constant and isothermal PVT
        table.
        Used by PvtTable to build it's default table if no parameter is passed.
        """
        r = 286.9  # Air individual gas constant [J/kg K]

        def temperature(p, h):
            h_lg = 2.260e6
            return (h - h_lg - h_l_ref) / cp_g_ref

        def ideal_gas_density_model(p, t):
            """
            :param p: pressure in Pa
            :param t: temperature in K
            """
            return p / (r * t)

        def constant_gas_density_model(p, t):
            return rho_g_ref + 0 * p

        def gas_density_derivative_respect_pressure_const_temperature(p, t):
            return 1 / (r * t)

        def gas_density_derivative_respect_temperature_const_pressure(p, t):
            return -p / (r * t**2)

        def gas_density_derivative_respect_pressure_const_enthalpy(p, t):
            return 1 / (r * t)

        def gas_density_derivative_respect_enthalpy_const_pressure(p, h):
            h_lg = 2.260e6
            return -p * cp_g_ref / (r * (h - h_lg - h_l_ref) ** 2)

        def constant_density_model(p, t):
            return rho_l_ref + 0 * p

        def oil_density_derivative_respect_pressure_const_temperature(p, t):
            return 0 * p

        def oil_density_derivative_respect_temperature_const_pressure(p, t):
            return 0 * p

        def oil_density_derivative_respect_pressure_const_enthalpy(p, t):
            return 0 * p

        def oil_density_derivative_respect_enthalpy_const_pressure(p, h):
            return 0 * p

        def oil_viscosity_model(p, t):
            return mu_l_ref + p * 0

        def water_constant_density_model(p, t):
            return rho_w_ref + 0 * p

        def water_density_derivative_respect_pressure_const_temperature(p, t):
            return 0 * p

        def water_density_derivative_respect_temperature_const_pressure(p, t):
            return 0 * p

        def water_density_derivative_respect_pressure_const_enthalpy(p, t):
            return 0 * p

        def water_density_derivative_respect_enthalpy_const_pressure(p, h):
            return 0 * p

        def water_viscosity_model(p, t):
            return mu_w_ref + p * 0

        def gas_viscosity_model(p, t):
            return mu_g_ref + p * 0

        def surface_tension_model(p, t):
            return s_ref + p * 0

        def gas_mass_fraction_model(p, t):
            return 0 * p

        def water_mass_fraction_model(p, t):
            return 0 * p

        def oil_specific_heat_model(p, t):
            return cp_l_ref + p * 0

        def water_specific_heat_model(p, t):
            return cp_w_ref + p * 0

        def gas_specific_heat_model(p, t):
            return cp_g_ref + p * 0

        def oil_specific_enthalpy_model(p, t):
            return cp_l_ref * t + p / rho_l_ref

        def water_specific_enthalpy_model(p, t):
            return cp_w_ref * t + p / rho_w_ref

        def gas_specific_enthalpy_model(p, t):
            h_lg = 2.260e6
            return cp_g_ref * t + h_lg + h_l_ref

        def oil_thermal_conductivity_model(p, t):
            return k_l_ref + p * 0

        def water_thermal_conductivity_model(p, t):
            return k_w_ref + p * 0

        def gas_thermal_conductivity_model(p, t):
            return k_g_ref + p * 0

        def gas_water_surface_tension_model(p, t):
            return s_gw_ref + p * 0

        def oil_water_surface_tension_model(p, t):
            return s_lw_ref + p * 0

        pressure_values = np.linspace(0.5, 1e10, 4)  # Pa (1e-5 to 1e5 in bar)
        enthalpy_values = np.linspace(2617360.0, 2869860, 30)

        temperature_values = temperature(pressure_values, enthalpy_values)

        gas_density_model = (
            ideal_gas_density_model if ideal_gas else constant_gas_density_model
        )

        t, p = np.meshgrid(temperature_values, pressure_values)
        h, p = np.meshgrid(enthalpy_values, pressure_values)

        data = [
            gas_density_model(p, t).flatten(),
            gas_density_derivative_respect_pressure_const_temperature(p, t).flatten(),
            gas_density_derivative_respect_temperature_const_pressure(p, t).flatten(),
            gas_density_derivative_respect_pressure_const_enthalpy(p, t).flatten(),
            gas_density_derivative_respect_enthalpy_const_pressure(p, h).flatten(),
            constant_density_model(p, t).flatten(),
            oil_density_derivative_respect_pressure_const_temperature(p, t).flatten(),
            oil_density_derivative_respect_temperature_const_pressure(p, t).flatten(),
            oil_density_derivative_respect_pressure_const_enthalpy(p, t).flatten(),
            oil_density_derivative_respect_enthalpy_const_pressure(p, h).flatten(),
            gas_viscosity_model(p, t).flatten(),
            oil_viscosity_model(p, t).flatten(),
            surface_tension_model(p, t).flatten(),
            gas_mass_fraction_model(p, t).flatten(),
            gas_specific_heat_model(p, t).flatten(),
            oil_specific_heat_model(p, t).flatten(),
            gas_specific_enthalpy_model(p, t).flatten(),
            oil_specific_enthalpy_model(p, t).flatten(),
            gas_thermal_conductivity_model(p, t).flatten(),
            oil_thermal_conductivity_model(p, t).flatten(),
        ]

        names = [
            "gas density",
            "gas density derivative pressure, constant temperature",
            "gas density derivative temperature, constant pressure",
            "gas density derivative pressure, constant enthalpy",
            "gas density derivative enthalpy, constant pressure",
            "oil density",
            "oil density derivative pressure, constant temperature",
            "oil density derivative temperature, constant pressure",
            "oil density derivative pressure, constant enthalpy",
            "oil density derivative enthalpy, constant pressure",
            "gas viscosity",
            "oil viscosity",
            "gas-oil surface tension",
            "gas mass fraction",
            "gas specific heat",
            "oil specific heat",
            "gas specific enthalpy",
            "oil specific enthalpy",
            "gas thermal conductivity",
            "oil thermal conductivity",
        ]

        if has_water:
            data += [
                water_constant_density_model(p, t).flatten(),
                water_density_derivative_respect_pressure_const_temperature(
                    p, t
                ).flatten(),
                water_density_derivative_respect_temperature_const_pressure(
                    p, t
                ).flatten(),
                water_density_derivative_respect_pressure_const_enthalpy(
                    p, t
                ).flatten(),
                water_density_derivative_respect_enthalpy_const_pressure(
                    p, h
                ).flatten(),
                water_viscosity_model(p, t).flatten(),
                water_mass_fraction_model(p, t).flatten(),
                water_specific_heat_model(p, t).flatten(),
                water_specific_enthalpy_model(p, t).flatten(),
                water_thermal_conductivity_model(p, t).flatten(),
                gas_water_surface_tension_model(p, t).flatten(),
                oil_water_surface_tension_model(p, t).flatten(),
            ]

            names += [
                "water density",
                "water density derivative pressure, constant temperature",
                "water density derivative temperature, constant pressure",
                "water density derivative pressure, constant enthalpy",
                "water density derivative enthalpy, constant pressure",
                "water viscosity",
                "water mass fraction",
                "water specific heat",
                "water specific enthalpy",
                "water thermal conductivity",
                "gas_water_surface_tension",
                "oil_water_surface_tension",
            ]

        data.append(temperature(p, h).flatten())
        names.append("temperature")

        return PvtModelPhTableParametersDescription(
            pressure_values=pressure_values,
            enthalpy_values=enthalpy_values,
            table_variables=data,
            variable_names=names,
            pressure_std=Scalar(1e5, "Pa"),
            temperature_std=Scalar(15, "degC"),
            gas_density_std=Scalar(rho_g_ref, "kg/m3"),
            oil_density_std=Scalar(rho_l_ref, "kg/m3"),
            water_density_std=Scalar(rho_w_ref, "kg/m3"),
            gas_oil_ratio=Scalar(0, "sm3/sm3"),
            gas_liquid_ratio=Scalar(0, "sm3/sm3"),
            water_cut=Scalar(0, "-"),
            total_water_fraction=Scalar(0, "-"),
            number_of_phases=3 if has_water else 2,
        )

    @staticmethod
    def create_empty():
        """
        Creates a dummy (empty) PH PVT Table parameters with no valid data.
        """
        return PvtModelPhTableParametersDescription(
            pressure_values=np.array([0.0]),
            enthalpy_values=np.array([0.0]),
            table_variables=[],
            variable_names=[],
            number_of_phases=-1,
        )

    @staticmethod
    def dummy_parameters_dict():
        """
        Creates a dummy PH PVT Table parameters dict to set in the Memento.
        """
        return {
            "pressure_values": np.array([0.0]),
            "enthalpy_values": np.array([0.0]),
            "table_variables": [],
            "variable_names": [],
        }

    def __eq__(self, other):
        """
        Need to re-implement the equality operator because ndarrays don't support equality, so the attr's generated
        __eq__ function does not work.
        """
        if type(self) is not type(other):
            return False

        if len(self.table_variables) != len(other.table_variables):
            return False

        for array1, array2 in zip(self.table_variables, other.table_variables):
            if not np.array_equal(array1, array2):
                return False

        return (
            (self.pressure_values == other.pressure_values).all()
            and (self.enthalpy_values == other.enthalpy_values).all()
            and self.variable_names == other.variable_names
            and self.pressure_std == other.pressure_std
            and self.temperature_std == other.temperature_std
            and self.number_of_phases == other.number_of_phases
        )


@attr.s(slots=True, auto_attribs=True)
class PvtModelsDescription:
    """
    Holds a PVT which is used by the simulator to obtain fluid characteristics, such as density and viscosity,
    given a certain pressure and temperature.

    This class is a holder for the different ways the user can enter PVT information in the application.

    :ivar correlations:
        Standard black-oil correlations found in the literature. The user can tune the parameters used by the correlations.

    :ivar compositions:
        Molar fluid compositions with molecular weights and densities for each component.
        It be light components and/or heavy fractions to be lumped into pseudo-components.

    :ivar tables:
        Load a complete PVT table obtained (usually) from lab results and generated by various software.
        Currently the user can import the table directly from a `.tab` file or a `.alfatable` file.

        The table parameter must be filled with a dictionary where the keys informs the name of the PVT and
        the values informs Path to a file with the Pvt model.

            - The value which holds the Path can be either relative or absolute.
            - The name of the pvt model from the Path can contains a 'pipe' character in order to select one of
              the multiples PVT tables in the same .tab file.

            .. rubric:: Example

            Absolute Path, using MyPvtModel

            >>> Path("/home/user/my_file.tab|MyPvtModel")

            Relative Path, using MyPvtModel

            >>> Path("./my_file.tab|MyPvtModel")

    :ivar pt_table_parameters:
        *INTERNAL USE ONLY*

        This attribute is populated when exporting a Study to a CaseDescription, and it holds a model representation
        of a PVT originated from a (.tab / .alfatable) file.

        Their usage is directly related to the export of a CaseDescription to a `.alfacase`/`.alfatable` file,
        where the original PVT file cannot be guaranteed to exist therefore the only reproducible way to recreate
        the PVT is trough the PvtModelPtTableParametersDescription.

    :ivar ph_table_parameters:
        *INTERNAL USE ONLY*

        This attribute is populated when exporting a Study to a CaseDescription, and it holds a model representation
        of a PVT originating from a (.tab / .alfatable) file. Also, it holds values from a Pressure-Enthalpy PVT table,
        in which temperature is one of the output/state variables.

        Their usage is directly related to the export of a CaseDescription to a `.alfacase`/`.alfatable` file,
        where the original PVT file cannot be guaranteed to exist therefore the only reproducible way to recreate
        the PVT is trough the PvtModelPhTableParametersDescription.

    .. include:: /alfacase_definitions/PvtModelsDescription.txt

    .. rubric:: Examples

    .. tab:: CaseDescription

        .. code-block:: python

            PvtModelsDescription(
                default_model="PVT1",
                tables={"PVT1": Path("./my_tab_file.tab")},
            )

    .. tab:: Schema

        .. code-block:: yaml

            pvt_models:
                default_model: PVT1
                tables:
                    PVT1: ./my_tab_file.tab

    """

    default_model: str | None = attr.ib(
        default=None, validator=optional(instance_of(str))
    )

    tables: dict[str, str | Path] = attr.ib(
        default=attr.Factory(dict), validator=dict_of((str, Path))
    )
    correlations: dict[str, PvtModelCorrelationDescription] = attrib_dict_of(
        PvtModelCorrelationDescription
    )
    compositional: dict[str, PvtModelCompositionalDescription] = attrib_dict_of(
        PvtModelCompositionalDescription
    )
    combined: dict[str, PvtModelCombinedDescription] = attrib_dict_of(
        PvtModelCombinedDescription
    )
    pt_table_parameters: dict[str, PvtModelPtTableParametersDescription] = (
        attrib_dict_of(PvtModelPtTableParametersDescription)
    )
    ph_table_parameters: dict[str, PvtModelPhTableParametersDescription] = (
        attrib_dict_of(PvtModelPhTableParametersDescription)
    )
    constant_properties: dict[str, PvtModelConstantPropertiesDescription] = (
        attrib_dict_of(PvtModelConstantPropertiesDescription)
    )

    @staticmethod
    def get_pvt_file_and_model_name(
        value: str | Path,
    ) -> tuple[Path, str | None]:
        """
        Parse the value provided from the user to get the path for the pvt file and if defined, the pvt model.
        """
        parts = str(value).split("|")
        model_name = None if len(parts) == 1 else parts[1].strip()
        return Path(parts[0].strip()), model_name


@attr.s(auto_attribs=True)
class TracerModelConstantCoefficientsDescription:
    """
    .. include:: /alfacase_definitions/TracerModelConstantCoefficientsDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_mass_fraction.txt
    """

    partition_coefficients: dict[str, ScalarDescriptionType] = attr.ib(
        default=attr.Factory(dict), validator=dict_of((Scalar, ScalarExpression))
    )


@attr.s(auto_attribs=True)
class TracersDescription:
    """
    .. include:: /alfacase_definitions/TracersDescription.txt
    """

    constant_coefficients: dict[str, TracerModelConstantCoefficientsDescription] = (
        attr.ib(
            default=attr.Factory(dict),
            validator=dict_of(TracerModelConstantCoefficientsDescription),
        )
    )


@attr.s(auto_attribs=True)
class PhysicsDescription:
    """
    .. include:: /alfacase_definitions/PhysicsDescription.txt
    """

    hydrodynamic_model: constants.HydrodynamicModelType = attrib_enum(
        default=constants.HydrodynamicModelType.FourFields
    )
    simulation_regime: constants.SimulationRegimeType = attrib_enum(
        default=constants.SimulationRegimeType.Transient
    )
    energy_model: constants.EnergyModel = attrib_enum(
        default=constants.EnergyModel.NoModel
    )
    solids_model: constants.SolidsModelType = attrib_enum(
        default=constants.SolidsModelType.NoModel
    )
    solids_model_plugin_id: str = attr.ib(default="", validator=instance_of(str))
    initial_condition_strategy: constants.InitialConditionStrategyType = attrib_enum(
        default=constants.InitialConditionStrategyType.Constant
    )
    restart_filepath: Path | None = attr.ib(
        default=None, validator=optional(instance_of(Path))
    )
    keep_former_results: bool = attr.ib(default=False, validator=instance_of(bool))
    emulsion_model_enabled: bool = attr.ib(default=True, validator=instance_of(bool))
    emulsion_relative_viscosity_model: constants.EmulsionRelativeViscosityModelType = (
        attrib_enum(default=constants.EmulsionRelativeViscosityModelType.Brinkman1952)
    )
    emulsion_pal_rhodes_phi_rel_100: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 0.765, "-")
    )
    emulsion_woelflin_a: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 4.2, "-")
    )
    emulsion_woelflin_b: ScalarDescriptionType = attrib_scalar(
        default=Scalar("dimensionless", 2.5, "-")
    )
    emulsion_table_based_rel_visc_curve: Curve = attrib_curve(
        default=Curve(
            image=Array("dimensionless", [1.0], "-"),
            domain=Array("volume per volume", [0.0], "m3/m3"),
        )
    )

    emulsion_relative_viscosity_tuning_factor: Curve = attrib_curve(
        default=Curve(
            image=Array("dimensionless", [1.0], "-"),  # tuning factor
            domain=Array("volume per volume", [0.0], "m3/m3"),  # water-cut
        )
    )

    emulsion_droplet_size_model: constants.EmulsionDropletSizeModelType = attrib_enum(
        default=constants.EmulsionDropletSizeModelType.Brauner2001
    )
    emulsion_inversion_point_model: constants.EmulsionInversionPointModelType = (
        attrib_enum(
            default=constants.EmulsionInversionPointModelType.BraunerUllmann2002
        )
    )
    emulsion_inversion_water_cut: ScalarDescriptionType = attrib_scalar(
        default=Scalar("volume per volume", 0.4, "m3/m3")
    )
    emulsion_model_plugin_id: str = attr.ib(default="", validator=instance_of(str))

    friction_factor_correlation_model: constants.FrictionFactorCorrelationModelType = (
        attrib_enum(default=constants.FrictionFactorCorrelationModelType.ModelDefault)
    )

    friction_factor_correlation_plugin_id: str = attr.ib(
        default="", validator=instance_of(str)
    )

    compositional_flash_model: constants.CompositionalFlashModelType = attrib_enum(
        default=constants.CompositionalFlashModelType.Builtin
    )

    compositional_flash_plugin_id: str = attr.ib(default="", validator=instance_of(str))

    flash_model: constants.FlashModel = attrib_enum(
        default=constants.FlashModel.HydrocarbonAndWater
    )
    correlations_package: constants.CorrelationPackageType = attrib_enum(
        default=constants.CorrelationPackageType.Classical
    )
    fluid_material_convection_correlation: constants.FluidMaterialConvectionCorrelation = attrib_enum(
        default=constants.FluidMaterialConvectionCorrelation.HasanKabir1994
    )
    steady_state_guess_initialization: constants.SteadyStateGuessInitializationType = (
        attrib_enum(
            default=constants.SteadyStateGuessInitializationType.QuasiHydrostatic
        )
    )
    inner_heat_transfer_conduction_enabled: bool = attr.ib(
        default=False, validator=instance_of(bool)
    )


@attr.s(auto_attribs=True)
class TimeOptionsDescription:
    """
    .. include:: /alfacase_definitions/TimeOptionsDescription.txt

    .. include:: /alfacase_definitions/list_of_unit_for_time.txt
    """

    stop_on_steady_state: bool = attr.ib(default=False, validator=instance_of(bool))
    automatic_restart_autosave_frequency: bool = attr.ib(
        default=True, validator=instance_of(bool)
    )
    initial_time: ScalarDescriptionType = attrib_scalar(
        default=Scalar("time", 0.0, "s")
    )
    final_time: ScalarDescriptionType = attrib_scalar(default=Scalar("time", 10.0, "s"))
    initial_timestep: ScalarDescriptionType = attrib_scalar(
        default=Scalar("time", 1e-4, "s")
    )
    minimum_timestep: ScalarDescriptionType = attrib_scalar(
        default=Scalar("time", 1e-12, "s")
    )
    maximum_timestep: ScalarDescriptionType = attrib_scalar(
        default=Scalar("time", 0.1, "s")
    )
    restart_autosave_frequency: ScalarDescriptionType = attrib_scalar(
        default=Scalar("time", 1, "h")
    )
    minimum_time_for_steady_state_stop: ScalarDescriptionType = attrib_scalar(
        default=Scalar("time", 0.0, "s")
    )


@attr.s(auto_attribs=True)
class NumericalOptionsDescription:
    """
    :ivar damp_slug_flow:
        Control whether the flow pattern transition involving slug flow should be dampened in a
        transient simulation. If it's ``True``, the flow pattern of the previous timestep will be
        copied to the current timestep in case the difference between the gas and liquid superficial
        velocities is close to that of the previous timestep.

    :ivar enable_fourier_timestep:
        Control whether pipes using the transient bidimensional wall model may have their timestep
        governed by the wall's Fourier (radial conduction) condition instead of only CFL, for
        control volumes where the fluid is (near) stagnant -- e.g. during a well shut-in.
        Defaults to ``False``.

    :ivar near_well_tolerance:
        Relative tolerance of the near-well non-linear solver.

    :ivar near_well_maximum_iterations:
        Maximum number of iterations of the near-well non-linear solver.

    .. include:: /alfacase_definitions/NumericalOptionsDescription.txt
    """

    nonlinear_solver_type: constants.NonlinearSolverType = attrib_enum(
        default=constants.NonlinearSolverType.AlfasimQuasiNewton
    )
    tolerance: FloatDescriptionType = attr.ib(
        default=1e-4,
    )
    maximum_iterations: int = attr.ib(default=5, converter=int)
    maximum_timestep_change_factor: ScalarDescriptionType = attr.ib(
        default=Scalar("dimensionless", 2.0, "-"),
        converter=float_to_scalar,
        metadata={"type": "scalar", "category": "dimensionless"},
    )
    maximum_cfl_value: ScalarDescriptionType = attr.ib(
        default=Scalar("dimensionless", 1.0, "-"),
        converter=float_to_scalar,
        metadata={"type": "scalar", "category": "dimensionless"},
    )
    relaxed_tolerance: FloatDescriptionType = attr.ib(
        default=0.0,
    )
    divergence_tolerance: FloatDescriptionType = attr.ib(
        default=-1.0,
    )
    friction_factor_evaluation_strategy: constants.EvaluationStrategyType = attrib_enum(
        default=constants.EvaluationStrategyType.TimeExplicit
    )
    simulation_mode: constants.SimulationModeType = attrib_enum(
        default=constants.SimulationModeType.Default
    )
    enable_solver_caching: bool = attr.ib(default=True)
    caching_rtol: FloatDescriptionType = attr.ib(default=1e-2)
    caching_atol: FloatDescriptionType = attr.ib(default=1e-4)
    always_repeat_timestep: bool = attr.ib(default=False, validator=instance_of(bool))
    damp_slug_flow: bool = attr.ib(default=False, validator=instance_of(bool))
    enable_fast_compositional: bool = attr.ib(default=True, validator=instance_of(bool))
    enable_fourier_timestep: bool = attr.ib(default=False, validator=instance_of(bool))
    near_well_tolerance: FloatDescriptionType = attr.ib(default=1e-6)
    near_well_maximum_iterations: IntDescriptionType = attr.ib(
        default=10, validator=instance_of(IntDescriptionType)
    )


@attr.s(frozen=True, auto_attribs=True)
class AlfasimVersionInfo:
    """
    Information about the ALFAsim release used to generate the alfacase file.

    Used for informational purposes only.

    .. include:: /alfacase_definitions/AlfasimVersionInfo.txt
    """

    #: Platform alfasim was running.
    platform: str = attr.ib()

    #: Release version.
    version: str = attr.ib()

    #: Internal revision hash.
    revision: str = attr.ib()

    #: Release date in 'YYYY-MM-DD h:m:s' format.
    date: str = attr.ib()


@attr.s(frozen=True, auto_attribs=True)
class MultipleRunsDescription:
    """
    The MultipleRunsDescription serves as a configuration schema for executing parametric analyses.
    It allows users to transform a static simulation into a dynamic one by defining a set of base
    variables and their corresponding variation.

    For instance, if user define the following scenario in ALFACASE file:

    .. tab:: MultipleRunsDescription

        .. code-block:: yaml

            multiple_runs:
                variables:
                    A: 1.0
                    B: 2.0
                runs:
                    1:
                        A: 1.1
                        b: 2.1
                    2:
                        A: 3
                        B: 4

            physics_description:
                emulsion_woelflin_a: A
                emulsion_woelflin_b: B

    Generates three simulation runs: a baseline using defined variable values, and two variants
    based on the values specified for parameter A and B.

    .. include:: /alfacase_definitions/MultipleRunsDescription.txt
    """

    variables: dict[str, Any] = attr.ib(default=attr.Factory(dict))
    runs: dict[str, dict[str, float]] = attr.ib(
        default=attr.Factory(dict), validator=dict_of((int, dict))
    )


@attr.s(auto_attribs=True)
class CaseDescription:
    """
    .. include:: /alfacase_definitions/CaseDescription.txt
    """

    name: str | None = attr.ib(default=None, validator=optional(instance_of(str)))
    alfasim_version_info: AlfasimVersionInfo | None = attrib_instance(
        AlfasimVersionInfo, is_optional=True
    )
    comment: str | None = attr.ib(default=None, validator=optional(instance_of(str)))
    physics: PhysicsDescription = attrib_instance(PhysicsDescription)
    time_options: TimeOptionsDescription = attrib_instance(TimeOptionsDescription)
    numerical_options: NumericalOptionsDescription = attrib_instance(
        NumericalOptionsDescription
    )
    plugins: list[PluginDescription] = attrib_instance_list(PluginDescription)
    ipr_models: IPRModelsDescription = attrib_instance(IPRModelsDescription)
    pvt_models: PvtModelsDescription = attrib_instance(PvtModelsDescription)
    tracers: TracersDescription = attrib_instance(TracersDescription)
    outputs: CaseOutputDescription = attrib_instance(CaseOutputDescription)
    pipes: list[PipeDescription] = attrib_instance_list(PipeDescription)
    nodes: list[NodeDescription] = attrib_instance_list(NodeDescription)
    wells: list[WellDescription] = attrib_instance_list(WellDescription)
    materials: list[MaterialDescription] = attrib_instance_list(MaterialDescription)
    walls: list[WallDescription] = attrib_instance_list(WallDescription)
    multiple_runs: MultipleRunsDescription = attrib_instance(MultipleRunsDescription)

    def _check_pvt_model_references(self, reset_invalid_reference: bool = False):
        """
        Check the consistence of the pvt_models, the following check are made:
        - The pvt files configured on case.pvt_models.tables must exist.
        - The property "default_model" must be a valid pvt_model defined on pvt_models
        - The property "pvt_model" that are defined can be None, if "default_model" is defined.
        - The property "pvt_model" from all elements that are defined must be a valid pvt_model
        - If default_model is None, all components that uses pvt_model must be defined.

        :param reset_invalid_reference:
            Set the element to None if a insistence is found instead of raising an exception.

        """
        from itertools import chain

        pvt_models_available = list(
            chain(
                self.pvt_models.tables.keys(),
                self.pvt_models.correlations.keys(),
                self.pvt_models.compositional.keys(),
                self.pvt_models.combined.keys(),
                self.pvt_models.pt_table_parameters.keys(),
                self.pvt_models.ph_table_parameters.keys(),
                self.pvt_models.constant_properties.keys(),
            )
        )
        if (
            self.pvt_models.default_model
            and self.pvt_models.default_model not in pvt_models_available
        ):
            if not reset_invalid_reference:
                raise InvalidReferenceError(
                    f"PVT model '{self.pvt_models.default_model}' select on 'default_model' is not declared on 'pvt_models', "
                    f"available pvt_models are: {', '.join(pvt_models_available)}"
                )
            self.pvt_models.default_model = None

        elements_without_pvt_model = []

        def _handle_invalid_reference(element, element_name, pvt_model_name):
            """
            Set the pvt_model from the element to None if reset_invalid_reference is activate, otherwise raise
            an exception informing the valid pvt_models.
            """
            invalid_pvt_model = (
                pvt_model_name and pvt_model_name not in pvt_models_available
            )
            pvt_model_needs_to_be_defined = not (
                self.pvt_models.default_model
                or pvt_model_name
                or reset_invalid_reference
            )
            # If model_default is not defined, and element doesnt have a pvt_model
            if pvt_model_needs_to_be_defined:
                elements_without_pvt_model.append(
                    element_name
                )  # Collect to raise at the end

            # If element has pvt_model assigned and it's not available
            elif invalid_pvt_model:
                if reset_invalid_reference:
                    element.pvt_model = None
                else:
                    raise InvalidReferenceError(
                        f"PVT model '{pvt_model_name}' selected on '{element_name}' is not declared on 'pvt_models', "
                        f"available pvt_models are: {', '.join(pvt_models_available)}"
                    )

        items: Iterator[NodeDescription | PipeDescription | WellDescription] = chain(
            self.nodes, self.pipes, self.wells
        )
        for element in items:
            _handle_invalid_reference(element, element.name, element.pvt_model)

            # Well has an annulus that also has a pvt_model but, doesn't have a name
            if isinstance(element, WellDescription):
                _handle_invalid_reference(
                    element.annulus,
                    f"Annulus from {element.name}",
                    element.annulus.pvt_model,
                )

        if elements_without_pvt_model:
            raise InvalidReferenceError(
                f"The following elements doesnt have a pvt_model assigned: {', '.join(elements_without_pvt_model)}.\n"
                f"Either assign a valid pvt_model on the element, or fill the default_model parameter."
            )

    def _check_pvt_model_files(self, reset_invalid_reference: bool = False):
        """
        Check the consistence of case.pvt_models.tables, the following check are made:
        - Ensure PVT files exist
        - Ensure that the PVT Model referred from inside the file exist

        :param bool reset_invalid_reference:
            Set the element to None if a insistence is found instead of raising an exception.
        """

        def _get_all_pvt_models_declared_on_file(file_path: Path) -> set[str]:
            """
            Read the pvt model file and return a tuple with all PVT Models declared on it
            """
            import csv
            import re

            all_pvt_models_declared = set()
            reader = csv.reader(file_path.read_text().splitlines(), delimiter=",")
            for line in reader:
                all_line_content = ",".join(line)
                if "PVTTABLE LABEL" in all_line_content:
                    matches = re.findall(r"LABEL\s+=\s+([^,]+)", all_line_content)
                    all_pvt_models_declared.add(
                        matches[0].replace('"', "").replace("'", "")
                    )

            return all_pvt_models_declared

        keys_from_pvt_tables_to_remove = []
        for key, value in self.pvt_models.tables.items():
            pvt_file, model_name = PvtModelsDescription.get_pvt_file_and_model_name(
                value
            )

            # Check if PVT files from case.pvt_models.tables exist
            if not Path(pvt_file).is_file():
                if not reset_invalid_reference:
                    raise InvalidReferenceError(
                        f"Error on '{key}', '{pvt_file}' is not a valid file"
                    )

                keys_from_pvt_tables_to_remove.append(key)
                continue

            # Check if user select PVT model is inside the file.
            if model_name:
                pvt_models_available_on_file = _get_all_pvt_models_declared_on_file(
                    pvt_file
                )
                if model_name not in pvt_models_available_on_file:
                    if not reset_invalid_reference:
                        raise InvalidReferenceError(
                            f"'{model_name}' could not be found on '{pvt_file.name}', available models are: '{', '.join(sorted(pvt_models_available_on_file))}'"
                        )
                    keys_from_pvt_tables_to_remove.append(key)

        for key in keys_from_pvt_tables_to_remove:
            del self.pvt_models.tables[key]

    def _check_restart_file(self) -> None:
        restart_file = self.physics.restart_filepath
        if restart_file is not None and not Path(restart_file).is_file():
            raise InvalidReferenceError(
                f"Restart file '{restart_file}' is not a valid file"
            )

    def _get_all_fluids(self) -> list[str]:
        """
        Returns a list of fluids names for all pvt models in the CaseDescription.
        """

        # Update this tuple when a new PVT Model is added.
        known_pvt_models = ("compositional", "combined", "correlations", "tables")
        all_fluids = [
            fluid
            for known_pvt_attr in known_pvt_models
            for pvt_model in getattr(self.pvt_models, known_pvt_attr).values()
            for fluid in getattr(pvt_model, "fluids", {}).keys()
        ]

        return all_fluids

    def _check_fluid_references(self, *, reset_invalid_reference: bool = False):
        """
        Checks if all referenced fluids have a definition in at least one of the PVTs

        :param bool reset_invalid_reference:
            If True, sets the element to None if an inconsistency is found instead of raising an exception.
        """
        from itertools import chain

        elements_with_invalid_fluid = []

        fluids_available = set(self._get_all_fluids())

        def _handle_invalid_fluid(element, element_name):
            if element.fluid and element.fluid not in fluids_available:
                if reset_invalid_reference:
                    element.fluid = None
                else:
                    elements_with_invalid_fluid.append(f"'{element_name}'")

        for node in self.nodes:
            _handle_invalid_fluid(node.pressure_properties, node.name)
            _handle_invalid_fluid(node.mass_source_properties, node.name)
            _handle_invalid_fluid(node.internal_properties, node.name)

        for pipe in self.pipes:
            _handle_invalid_fluid(pipe.initial_conditions, pipe.name)
            for name, equip in chain(
                pipe.equipment.mass_sources.items(),
                pipe.equipment.reservoir_inflows.items(),
            ):
                _handle_invalid_fluid(equip, f"{name} from {pipe.name}")

        for well in self.wells:
            _handle_invalid_fluid(well.initial_conditions, well.name)
            _handle_invalid_fluid(
                well.annulus.initial_conditions,
                f"Annulus from {well.name}",
            )
            for name, near_well in well.equipment.near_wells.items():
                _handle_invalid_fluid(near_well, f"{name} from {well.name}")

        if elements_with_invalid_fluid:
            raise InvalidReferenceError(
                f"The following elements have an invalid fluid assigned: {', '.join(sorted(elements_with_invalid_fluid))}.\n"
            )

    def _check_near_well_placement(self) -> None:
        """
        Checks that no pipe holds a near-well, a near-well being the reservoir around a well.

        Not part of `reset_invalid_references`: the near-well is kept, and the application flags it.
        """
        near_wells_on_pipes = [
            f"'{name} from {pipe.name}'"
            for pipe in self.pipes
            for name in pipe.equipment.near_wells
        ]
        if near_wells_on_pipes:
            raise InvalidReferenceError(
                f"A near-well can only be placed on a well, but the following are on a pipe: "
                f"{', '.join(sorted(near_wells_on_pipes))}.\n"
            )

    def ensure_valid_references(self) -> None:
        """
        Ensure that all attributes that uses references has consistent values, otherwise an exception is raised.
        # TODO: ASIM-3635: Add Check for source and target parameters of PipeDescription
        # TODO: ASIM-3635: Add Check for stagnant_fluid parameters of WellDescription
        # TODO: ASIM-3635: Add Check for top_node parameter of AnnulusDescription
        """
        self._check_pvt_model_files()
        self._check_pvt_model_references()
        self._check_restart_file()
        self._check_fluid_references()
        self._check_near_well_placement()
        self.ensure_unique_names()

    def reset_invalid_references(self):
        """
        Reset all attributes that uses references to None if the reference is invalid.
        """
        self._check_pvt_model_files(reset_invalid_reference=True)
        self._check_pvt_model_references(reset_invalid_reference=True)
        self._check_fluid_references(reset_invalid_reference=True)

    def ensure_unique_names(self):
        """
        Ensure that elements that can be referenced by name have a unique name,
        raising `InvalidReferenceError` if some elements have the same name .
        """
        import collections
        from collections import Counter

        duplicate_names = collections.defaultdict(list)

        def get_duplicate_keys(counter):
            return [key for key, value in counter.items() if value > 1]

        all_node_names = [i.name for i in self.nodes]
        all_pipes_names = [i.name for i in self.pipes]
        all_wells_names = [i.name for i in self.wells]
        all_walls_names = [i.name for i in self.walls]
        all_material_names = [i.name for i in self.materials]
        all_pvt_names = list(self.pvt_models.tables.keys())
        all_pvt_names += list(self.pvt_models.correlations.keys())
        all_pvt_names += list(self.pvt_models.compositional.keys())
        all_pvt_names += list(self.pvt_models.combined.keys())

        all_fluids = self._get_all_fluids()

        duplicate_names["Nodes"] = get_duplicate_keys(Counter(all_node_names))
        duplicate_names["Pipes"] = get_duplicate_keys(Counter(all_pipes_names))
        duplicate_names["Wells"] = get_duplicate_keys(Counter(all_wells_names))
        duplicate_names["Walls"] = get_duplicate_keys(Counter(all_walls_names))
        duplicate_names["Materials"] = get_duplicate_keys(Counter(all_material_names))
        duplicate_names["PVT"] = get_duplicate_keys(Counter(all_pvt_names))
        duplicate_names["Fluids"] = get_duplicate_keys(Counter(all_fluids))

        def get_error_msg():
            output = []
            for key, value in sorted(duplicate_names.items()):
                if value:
                    output.append(f"{key}:")
                    formatted_names = "\n    - ".join(name for name in value)
                    output.append(f"    - {formatted_names}")
            return "\n".join(output)

        if any(value for key, value in duplicate_names.items()):
            raise InvalidReferenceError(
                f"Elements that can be referenced must have a unique name, found multiples definitions of the following items:\n"
                f"{get_error_msg()}"
            )

        # Check unique name between elements
        duplicate_names["Nodes and Wells"] = get_duplicate_keys(
            Counter(all_wells_names + all_node_names)
        )
        duplicate_names["Pipes and Wells"] = get_duplicate_keys(
            Counter(all_wells_names + all_pipes_names)
        )

        if any(value for key, value in duplicate_names.items()):
            raise InvalidReferenceError(
                f"Some different type of elements needs to have unique name between them, found duplicated names for the following items:\n"
                f"{get_error_msg()}"
            )
