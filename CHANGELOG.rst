=========
CHANGELOG
=========

1.11.0 (UNRELEASED)
===================

* Add the ``calculate_compositional_flash`` solver hook. It lets a plugin replace ALFAsim's compositional PT flash, computing the phase split of a batch of points at once. Its inputs and outputs are the ``CompositionalFlashInput``, ``CompositionalFlashOutput`` and ``CompositionalFlashFluid`` structs, with the ``CompositionalFlashPhaseLabel`` and ``CompositionalFlashEosType`` enums, declared in the new ``alfasim_sdk_api/compositional_flash.h`` header.
* Add ``compositional_flash_model`` and ``compositional_flash_plugin_id`` attributes to ``PhysicsDescription``, and the ``CompositionalFlashModelType`` enum. They select whether compositional fluids use ALFAsim's own flash (``CompositionalFlashModelType.Builtin``, the default) or the one of the given plugin (``CompositionalFlashModelType.FromPlugin``).

1.10.0 (2026-12-18)
===================

* Add ``FlowRateLiquidGlrWc`` option to ``MassSourceType``, in which a mass source is given by its standard liquid volumetric flow rate, gas-liquid ratio and water cut. Add the ``liquid_volumetric_flow_rate_std`` and ``gas_liquid_ratio`` attributes to ``MassSourceNodePropertiesDescription`` and ``MassSourceEquipmentDescription``.
* Add ``roughness`` category to the unit system, with a curated set of units (``m``, ``mm``, ``cm``, ``um`` and ``in``) more appropriate for roughness magnitudes than the full ``length`` unit list. ``inner_roughness`` (in ``CasingSectionDescription``, ``TubingDescription``, ``OpenHoleDescription`` and ``WallDescription``) and ``roughnesses`` (in ``PipeSegmentsDescription``) now use this category instead of ``length``.
* Add ``get_wall_radial_nodes_temperature`` solver API function. It gets the temperature of every radial mesh node for a given control volume, including nodes internal to a wall layer when the radial mesh is refined.
* Add ``enable_fourier_timestep`` attribute to ``NumericalOptionsDescription``. It controls whether pipes using the transient bidimensional wall model may have their timestep governed by the Fourier condition instead of only CFL. The Fourier timestep control is applied when the fluid is (nearly) stagnant, such as during a well shut-in.
* Add ``inner_heat_transfer_conduction_enabled`` attribute to ``PhysicsDescription`` (default ``False``). When enabled, the heat transfer coefficient inside the tubing (not the annulus) uses the Nusselt number of a stagnant fluid exchanging heat only by transient conduction, instead of the forced and natural convection correlations.
* Add ``near_well_tolerance`` and ``near_well_maximum_iterations`` attributes to ``NumericalOptionsDescription``. They are the relative tolerance and the maximum number of iterations of the near-well non-linear solver.
* Add ``NearWellEquipmentDescription`` and the ``near_wells`` attribute to ``EquipmentDescription``, for the near-well equipment: a two-phase (water and oil) reservoir simulation around the well. Add the ``NearWellCompositionType`` enum, which states whether a near-well composition is given as the oil mass fraction or the oil saturation. ``CaseDescription.ensure_valid_references`` raises ``InvalidReferenceError`` for a near-well placed on a pipe. ``NearWellEquipmentDescription.radial_divisions`` and ``angular_divisions`` accept an ``IntExpression``.
* Add ``initial_porosity`` attribute to ``MaterialDescription``. It is the porosity of the material at the surface and, together with ``compaction_coefficient``, determines the porosity of a formation layer made of this material, which is used to calculate its effective properties (density, heat capacity and thermal conductivity).
* Add ``compaction_coefficient`` attribute to ``MaterialDescription``. It describes how the porosity of the material decreases with depth due to compaction.
* Add ``pore_fluid_material`` attribute to ``MaterialDescription``. It is the name of the fluid-type material (``MaterialType.Fluid``) that fills the pores of the material. Any fluid material of the case can be used, either a default one that comes from ``DEFAULT_MATERIALS`` or a user-defined one. If not given, ``Brine`` is used.
* Add ``Formation`` option to ``MaterialType``. It represents a porous rock material used in the formation layers of a well, and is the only type for which ``initial_porosity``, ``compaction_coefficient`` and ``pore_fluid_material`` are used.
* Add ``wall_friction_tuning_factor`` and ``interfacial_friction_tuning_factor`` attributes to ``PipeDescription`` and ``WellDescription``. They are dimensionless multipliers (default ``1.0``, must be positive) applied to the wall and interfacial friction factors of the pipe or well.
* Add ``flow_pattern_model`` and ``regime_capturing_mesh_threshold`` attributes to ``WellDescription``, mirroring ``PipeDescription``. They select the flow pattern model of the well (default ``FlowPatternModel.UnitCell``), which also applies to its annulus. ``regime_capturing_mesh_threshold`` accepts an expression.
* Fix the alfacase loader ignoring ``flow_pattern_model`` and ``regime_capturing_mesh_threshold`` of ``PipeDescription``: pipes were always loaded with the Unit Cell model.

1.9.0 (2026-08-28)
==================

* Add ``wall_layer_n_internal_nodes`` attribute to ``EnvironmentDescription``. It refines the radial mesh within each wall layer for the transient wall heat transfer models.
* Add ``formation_n_layers`` and ``formation_thickness_ratio`` attributes to ``EnvironmentDescription``. They control the discretization of the rock formation surrounding a well for heat transfer purposes.
* Add ``get_wall_layer_center_temperature`` solver API function. It gets the temperature at the radial center of a wall layer, for a given control volume, using the layer's nearest radial node(s).

1.8.0 (2026-07-17)
==================

* Add ``growth rate`` category to the unit system, with units of velocity.

1.7.0 (2026-06-26)
==================

* Add TransientBidimensional option to PipeThermalModelType which represents when a 2D mesh will be used to compute wall heat transfer.

1.6.0 (2026-05-18)
==================

* Allow users to configure parametric runs in alfacase file.
* Added ``damp_slug_flow`` attribute to ``NumericalOptionsDescription``. It controls whether the flow pattern transition involving slug flow should be dampened in a transient simulation. If it's ``True``, the flow pattern of the previous timestep will be copied to the current timestep in case the difference between the gas and liquid superficial velocities is close to that of the previous timestep.
* ALFAsim SDK now requires Python 3.12.

1.5.1 (2026-01-08)
==================

* **Breaking Change**: The function ``convert_description_to_alfacase`` has been removed from the public API, use ``generate_alfacase_file`` instead.

* Add ``progressive_cavity_pump`` as a new pump type option in ``PumpType`` enum.
* Add ``pcp_viscosity_correction_enabled`` attribute to ``PumpEquipmentDescription``.
* Add ``pcp_reference_viscosity`` attribute to ``PumpEquipmentDescription``.
* Add ``pcp_reference_density`` attribute to ``PumpEquipmentDescription``.
* Add ``pcp_reference_temperature`` attribute to ``PumpEquipmentDescription``.
* Add ``plunger_diameter`` attribute to ``PumpEquipmentDescription``.
* Add ``stroke_length`` attribute to ``PumpEquipmentDescription``.
* Add ``pump_speed`` attribute to ``PumpEquipmentDescription``.
* Add ``slip_coefficient`` attribute to ``PumpEquipmentDescription``.
* Add ``volumetric_efficiency`` attribute to ``PumpEquipmentDescription``.


1.4.0 (2025-11-14)
==================

* Types are now exported and can be verified by type-checkers such as ``mypy``.
* ``PhysicsDescription.restart_point_key`` has been removed: it did not make sense in the context of a ``case`` file as it referenced data inside the ``.data`` directory. The only way to configure restart is using ``PhysicsDescription.restart_filepath``.
* The ``ModelDefault`` member has been removed from the following enums:

  * ``EmulsionRelativeViscosityModelType``: Replace by ``EmulsionRelativeViscosityModelType.Brinkman1952``.
  * ``EmulsionDropletSizeModelType``: Replace by ``EmulsionDropletSizeModelType.Brauner2001``.
  * ``EmulsionInversionPointModelType``: Replace by ``EmulsionInversionPointModelType.BraunerUllmann2002``.

1.3.0 (2025-10-07)
==================

* Add ``steady_state_guess_initialization`` attribute to ``PhysicsDescription`` and ``SteadyStateGuessInitializationType`` enum to support different steady state initial guess calculation strategies.
* Add ``friction_factor_correlation_model`` and ``friction_factor_correlation_plugin_id`` attribute to ``PhysicsDescription`` to support different friction factor correlation models through alfacase.


1.2.0 (2025-09-19)
==================
* Add ``constant_properties`` pvt to be a valid reference in CaseDescription.
* Add backward compatibility for alfacase files which does not specify the version in plugins.
* Add ``version`` property for ``PluginsDescription``
* **Breaking Change**: Add ``alfasim_get_version`` GUI specification hook to be implemented by plugins.
* **Breaking Change**: ``HydrodynamicModelType.ThreeLayersNoBubbleGasOilWater``  renamed to ``HydrodynamicModelType.TwoLayersGasOilWater``.
* Update barril constrain to allow barril from the major version 2.


1.1.0 (2025-05-28)
==================

* **Breaking Change**: Remove the ``result_directory`` attribute from all the result metadata objects declared in ``result_reader.aggregator`` module and instead demand it to be passed as argument to the result reading functions (``read_time_sets``, ``read_history_matching_result`` and so on); do so to ensure metadata is independent from the result file location, as demanded by the new ALFAsim client/server architecture.
* **Breaking Change**: Changed the return value of the ``status`` property of the ``Results`` reader, from a json file path to a dict with the status data already inplace.


1.0.1 (2025-09-29)
==================

* Relax barril constrain (barril version 2 has no breaking changes).


1.0.0 (2025-02-07)
==================

* We have decided internally to revert the versioning schema back to SemVer, starting at ``1.0.0``, in order to improve better backward and forward compatibility support for plugins.
* Fix bug related to Probabilistic History Matching result reader. The shape of result was wrong.
* Add the heat transfer mechanism for fluid materials composed by a parcel of radiation and convection.
* Add ``PvtModelConstantPropertiesDescription``: This model is used to define the PVT properties for a fluid with constant values.
* Changed the constructor of result metadata objects in ``alfasim_sdk.result_reader.aggregator`` from ``attr`` to ``dataclasses.dataclass`` to make then more easily integrated into the (de)serialization engine of popular packages such as ``pyserde`` and ``pydantic``.
* Changed function ``read_global_sensitivity_coefficients`` and ``read_uncertainty_propagation_results`` to accept multiple keys so it can perform bulk reads without having to open the result file every time.
* Added ``GlobalSensitivityAnalysisResults``, ``HistoryMatchingDeterministicResults``, ``HistoryMatchingProbabilisticResults`` and ``UncertaintyPropagationResults``, which are objects to read and interact with the Uncertainty Quantification analyses results in a more user-friendly way.
* Plugins can now define tables that contain references to other objects.

2024.2 (2024-09-10)
===================

* Added support to read historic data curves directly from the results of History Matching analyses.
* Added support for warning and information logging.


2024.1 (2024-05-27)
===================

* Changed version scheme to match the one used in ALFAsim.
* Added an optional ``alfasim_version_info`` field to .alfacase files, filled in automatically when the file is generated by ALFASim.
* Added an optional ``comment`` field to .alfacase files which can hold arbitrary text, where users or tools can annotate any information or data they deem relevant.
* Fixed loading of Controller equipment.


0.20.0 (2024-04-03)
===================

* Version bump to synchronize with ALFAsim (no relevant changes).


0.19.0 (2024-01-02)
===================

* Added support for user plugins have multiple python source files, the "user plugin entry point" logic is unchanged, but extra python code could be placed in `alfasim_sdk_plugins.<plugins_id>` and be imported at runtime;
* Added ``enable_fast_compositional`` attribute to ``NumericalOptionsDescription``.


0.18.0 (2023-10-13)
===================

* Added support for Python 3.10.
* Dropped support for EOL Python 3.6 and 3.7.
* Remove pins for ``strictyaml`` and no longer require ``ruamel.yaml``.


0.17.0 (2023-09-01)
===================

* Disable internal hdf file locks.

* Added ``esp_thermal_efficiency_model`` attribute to ``PumpEquipmentDescription``.

* Added ``esp_manufacturer`` and ``esp_model`` attributes to ``PumpEquipmentDescription``.

* Removed ``user_defined_esp_table`` and ``esp_parameters`` from ``PumpEquipmentDescription``.

* ``pyinvoke`` is now used to manage plugins tasks.


0.16.3 (2023-10-11)
===================

* Loose pinned requirements for ``barril``.

0.16.0 (2023-02-09)
===================

* Added support to export and import configuration data from plugins.

* Added a fixture ``alfasim_runner`` (add to pytest relevant configuration ``alfasim_sdk.testing.fixtures`` to use it) to allow plugin authors to run their plugin against an installed version of ALFAsim in a test environment.

* Added a helper to read ALFAsim simulation results (``alfasim_sdk.result_reader.reader.Results``).

* Added ``heads```, ``efficiencies``, and ``powers`` attributes to ``TablePumpDescription``.

* Added ``esp_viscosity_model`` attribute to ``PumpEquipmentDescription``.

* Added ``user_defined_esp_table`` and ``esp_parameters`` attributes to ``PumpEquipmentDescription``. Now, an ESP can be created as ``eps_parameters`` = [``user_defined`` or ``catalog``].  When it's created as ``user_defined``, the pump table is read from a ``user_defined_esp_table``. Otherwise, is read from a ``esp_table``.


0.15.0 (2022-11-29)
===================

* **Breaking Change**: Available units for category ``angle per time`` have been restricted to ``Hz``, ``rpm`` and ``rad/s`` only;


0.14.3 (2023-04-26)
===================

* Hot fix release, loosing pin requirements for `barril`.

0.14.2 (2023-04-26)
===================

* Problem during deploy.

0.14.1 (2023-04-26)
===================

* Problem during deploy.

0.14.0 (2022-07-19)
===================

* Add Electric Submersible Pump (ESP) input for ``PumpEquipmentDescription``. The new inputs are:

  - ``esp_table``: table created through ``TablePumpDescription``
  - ``esp_speed_input_type``: type of speed input ``Constant`` or ``Transient``
  - ``esp_speed``: constant speed value
  - ``esp_speed_curve``: curve defining time vs speed values
  - ``esp_number_of_stages``: number of stages for ESP
  - ``esp_reference_density``: rated density used to defined the ``esp_table``

* **Breaking Change**: Change in ``PhysicsDescription``: split emulsion model into relative viscosity, droplet size, and inversion point models and a flag to activate the emulsion models.

* Examples on how to update previous .alfacase files with emulsion model:

  - Relative viscosity model:

    * Before::

        emulsion_model: taylor1932

    * After::

        emulsion_model_enabled: True
        emulsion_relative_viscosity_model: taylor1932

  - Droplet size model:

    - Before::

        emulsion_model: hinze1955

    - After::

        emulsion_model_enabled: True
        emulsion_droplet_size_model: hinze1955

  - Inversion point model:

    - Before::

        emulsion_model: brinkman1952_and_yeh1964

    - After::

        emulsion_model_enabled: True
        emulsion_inversion_point_model: brinkman1952_and_yeh1964

* **Breaking Change**: change signature of hook ``calculate_relative_emulsion_viscosity``. This hook is also receiving the fluid temperature and a flag indicating whether the dispersion is water in oil or oil in water;

* Add new emulsion relative viscosity models:

  - ``pal_rhodes1989``;
  - ``ronningsen1995``;
  - ``volumetric_weight``;
  - ``woelflin_1942``;
  - ``barnea_mizrahi1976``;
  - ``table_based``;

* Add emulsion constant inversion point model;

* Add emulsion relative viscosity tuning factor;

* Fix ``automatic_profile_frequency`` and ``automatic_trend_frequency`` parameters being ignored in ``convert_alfacase_to_description``;


0.13.0 (2022-04-19)
===================

* Add black-oil properties to PVT Correlations case description ``PvtModelCorrelationDescription``

* **Breaking Change**: Change in ``PvtModelsDescription`` renamed experimental compositional models holder property from ``compositions`` to ``compositional``;

* Example on how to update previous .alfacase files with compositional PVT models:

  - Before::

      pvt_models:
        compositions:
          Compositional model 1:
            equation_of_state_type: pvt_compositional_peng_robinson
            ...  # Other properties

  - After::

      pvt_models:
        compositional:
          Compositional model 1:
            equation_of_state_type: pvt_compositional_peng_robinson
            ...  # Other properties

* **Breaking Change**:  Change signature of hook ``update_internal_deposition_layer``. Now, instead of the deposition thickness, it is returned the phase index of phase being deposited and the thickness variation rate.
* **Breaking Change**:  Change signature of hook ``calculate_relative_emulsion_viscosity`` and function ``get_relative_emulsion_viscosity``. Indices of continuous and dispersed fields were removed.
* Add ``ControllerTrendDescription``, a new type of trend available in ``TrendsOutputDescription``.
* Add method ``get_deposition_thickness`` to retrieve the current thickness of a phase deposited on pipe wall.
* Add ``flow_pattern_model`` and ``regime_capturing_mesh_treshold`` attributes to ``PipeDescription``.
* Add Combined PVT model description classes (``PvtModelCombinedDescription`` and ``CombinedFluidDescription``).


0.12.0 (2022-01-18)
===================

* **Breaking Change**: Change in ``AnnulusDescription`` to support different types of annulus equipment. Now ``AnnulusDescription`` has an attribute ``AnnulusEquipmentDescription``, which holds a dict that can contain multiple different equipment types, for which the current available options are:

  - ``LeakEquipmentDescription``;
  - ``GasLiftValveEquipmentDescription``;

* Example on how to update previous .alfacase files with annulus equipment:

  - Before::

      annulus:
        gas_lift_valve_equipment:
          Gas Lift Valve (Well 1 > Annulus) 1:
            position:
              value: 100.0
              unit: m
            ...  # Other properties

  - After::

      annulus:
        equipment:
          gas_lift_valves:
            Gas Lift Valve (Well 1 > Annulus) 1:
              position:
                value: 100.0
                unit: m
              ...  # Other properties

* Removed *force per square velocity* unit definition, it is present in the new barril version.


0.11.0 (2021-11-30)
===================

* **Breaking Change**: Change ``TrendOutputDescription`` to support different trends types. Now trends in ``CaseOutputDescription`` are an object of ``TrendsOutputDescription`` that contains a list for each trend type. The available trend types are:

  - ``PositionalPipeTrendDescription``;
  - ``GlobalTrendDescription``;
  - ``OverallPipeTrendDescription``;
  - ``EquipmentTrendDescription``;
  - ``SeparatorTrendDescription``;

* Add new API functions related to Multi-Field Description info: ``get_number_of_fields``, ``get_number_of_phases``, ``get_number_of_layers`` and ``get_number_of_phase_pairs``.
* Add new API functions related to Multi-Field Description phase and field ids: ``get_phase_id_of_fields``, ``get_field_ids_in_layer`` and ``get_phase_pair_id``.
* Add LeakEquipment equipment.
* Add SurgeVolumeOptionsDescription (optional, used by PositionalPipeTrendDescription to hold some input for surge volume curves calculation).


0.10.1 (2021-06-30)
===================

* Temporarily pin ``strictyaml`` dependency due to conflicts.


0.10.0 (2021-06-29)
===================

* Add a new category ``gas standard volume`` from quantity ``standard volume``.
* Add transient input for:
    - ``MassSourceNode`` and ``MassSourceEquipment``: ``temperature``, ``volumetric_flow_rates_std``, ``mass_flow_rates``, ``total_mass_flow_rate``, ``water_cut``, ``gas_oil_ratio``;
    - ``PressureNode`` and ``ReservoirInflowEquipment``: ``pressure``, ``temperature``, ``mass_fractions``, ``volume_fractions``, ``gas_liquid_ratio``, ``gas_oil_ratio``, ``water_cut``;
    - ``LinearIPR``: ``well_index``;
    - ``HeatSourceEquipment``: ``power``;
* Add two new hooks to calculate solids model (for slurry viscosity and slip velocity).
* **Breaking Change**: Change ``OpeningCurveDescription`` (``opening_curve`` attribute) for ``Curve`` from barril.
* **Breaking Change**: Change signature of ``HOOK_INITIALIZE_STATE_VARIABLES_CALCULATOR``.
* **Breaking Change**: Change signature of ``HOOK_CALCULATE_RELATIVE_EMULSION_VISCOSITY``.
* Add new API function ``get_relative_emulsion_viscosity`` which is a helper function that can be used in the Hooks of Liquid-Liquid Mechanistic Model.


0.9.0 (2021-05-04)
==================

* Add new CLI command called ``update``. It updates files automatically generated by alfasim-sdk.
* Add gas and liquid separation efficiency to ``Separator`` model.
* **Breaking Change**: Replaced radius from ``Separator`` geometry definition by diameter.
* Add new hook to calculate relative emulsion viscosity and also add the possibility of choosing it in the ``PhysicsDescription``.


0.8.0 (2021-04-12)
==================

* Add context support on ``alfasim_configure_fields``, ``alfasim_configure_layers`` and ``alfasim_configure_phases``.
* Change category for ``volumetric_flow_rates_std` from ``volume flow rate`` to ``standard volume per time``.
* Rename ``convert_alfacase_to_case`` to ``convert_alfacase_to_description``.
* Add new category: ``gas standard volume per time``, with same units as ``standard volume per time``.
* Drop ``B_parameter`` as Lee-Chien method for surface tension is not supported anymore.
* Add option to set the category for ``SecondaryVariable`` object
* Add ``WallsWithoutEnvironment`` to ``PipeEnvironmentHeatTransferCoefficientModelType`` enum.
* Add properties that control automatic definition of restart autosave, trend and profile saving frequency to ``TimeOptionsDescription`` and ``CaseOutputDescription``.
* Update documentation of ``get_simulation_array``, the wetted perimeters of layers are available.
* Add new API functions related Liquid-Liquid Mechanistic Model Hooks.
* Add four new hooks to calculate the Liquid-Liquid Mechanistic Model.

0.7.0 (2020-11-20)
==================

* Add support for alfacase.
* Released with ALFAsim 1.8.0.


0.6.1 (2020-10-30)
==================

* Internal release only.


0.6.0 (2020-10-29)
=================

* Invalid release due to packaging error.

0.5.0
======

* Remove api functions `get_wall_layer_id` and `set_wall_layer_property`.
* Add `thickness`, `density`, `heat_capacity`, `thermal_conductivity` parameters on `update_internal_deposition_layer`

0.4.0
======

* Add new API functions related unit cell model friction factor hooks.

* Add two new hooks to calculate the unit cell model friction factor for stratified and annular flows.

0.3.0
======

* Adopt terminology gas-oil-water

* Add a new hook to evaluate the thickness of the deposited layer at the inside of the pipeline walls and it accounts for the diameter reduction.

* Rename HydrodynamicModelType items from snake_case to CamelCase, a backward compatibility option is kept.

0.2.0
======

* Add "required-alfasim-sdk" key on plugin.yaml to identify the required version of alfasim-sdk.

0.1.0
======

* First release.
