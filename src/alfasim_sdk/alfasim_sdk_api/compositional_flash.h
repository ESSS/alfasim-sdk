#ifndef _H_ASIM_SDK_COMPOSITIONAL_FLASH
#define _H_ASIM_SDK_COMPOSITIONAL_FLASH

/*! @file */

/*!
    Version of the compositional flash structs defined in this header.

    Structs only grow at their end. ALFAsim fills `struct_version` and `struct_size` of every
    struct it passes, so a plugin built against an older header can still read the fields it
    knows.
*/
#define COMPOSITIONAL_FLASH_STRUCT_VERSION 1

/*!
    Maximum number of phases of a flash result, which is the stride of the per-phase arrays.
*/
#define COMPOSITIONAL_FLASH_MAX_PHASES 3

/*!
    Label of each phase slot in a compositional flash result.
*/
enum CompositionalFlashPhaseLabel
{
    FLASH_PHASE_UNUSED=-1, /*!< The slot holds no phase.*/
    FLASH_PHASE_GAS=0, /*!< Gas (vapor) phase.*/
    FLASH_PHASE_OIL=1, /*!< Oil (hydrocarbon liquid) phase.*/
    FLASH_PHASE_AQUEOUS=2 /*!< Aqueous liquid phase, only in three-phase flashes.*/
};

/*!
    Cubic equation of state configured in ALFAsim for the fluid.
*/
enum CompositionalFlashEosType
{
    FLASH_EOS_PENG_ROBINSON=0, /*!< Peng-Robinson.*/
    FLASH_EOS_SOAVE_REDLICH_KWONG=1 /*!< Soave-Redlich-Kwong.*/
};

/*!
    Description of one compositional fluid, after ALFAsim's heavy-fraction lumping.

    The components are the ones of the compositional tracers. Different fluids of the same
    simulation may have different pseudo-component properties under the same index, so a
    plugin must key anything it derives from this description by `fluid_key` (see
    `CompositionalFlashInput`). All arrays have `n_components` entries, except `bip`.
*/
struct CompositionalFlashFluid
{
    int struct_version;
    int struct_size;
    int n_components;
    const char* const* component_names;
    int water_component_index; /*!< Index of H2O, or -1 if the fluid has no water.*/
    int eos_type; /*!< A `CompositionalFlashEosType` value.*/
    const double* Mw; /*!< Molecular weight [kg/mol].*/
    const double* Pc; /*!< Critical pressure [Pa].*/
    const double* Tc; /*!< Critical temperature [K].*/
    const double* omega; /*!< Acentric factor [-].*/
    const double* Vc; /*!< Critical volume [m3/mol].*/
    const double* Tb; /*!< Normal boiling temperature [K].*/
    const double* peneloux_c; /*!< Peneloux volume shift [m3/mol]; null if not used.*/
    /*!
        Binary interaction parameters [-], a symmetric [n_components x n_components] matrix.
    */
    const double* bip;
    int try_three_phases; /*!< Non-zero if an aqueous phase may be found.*/
    int consider_water_in_non_aqueous_phases; /*!< Non-zero if water also goes to gas/oil.*/
    /*!
        Molar composition the fluid is defined with [-]. Points of a simulation drift away
        from it as fluids mix, but it is a fixed reference, e.g. for a critical point.
    */
    const double* feed_composition;
};

/*!
    Inputs of a batched PT flash. Matrices are row-major, one row per point.
*/
struct CompositionalFlashInput
{
    int struct_version;
    int struct_size;
    /*!
        Identifies the fluid during the whole simulation, the same for every call that uses
        `fluid`. Lets the plugin cache what it builds from the fluid description.
    */
    int fluid_key;
    const struct CompositionalFlashFluid* fluid;
    int n_points;
    int n_components;
    const double* P; /*!< Pressure [Pa], [n_points].*/
    const double* T; /*!< Temperature [K], [n_points].*/
    const double* z; /*!< Global molar composition [-], [n_points x n_components].*/
    /*!
        Initial guess of the gas/oil K-values [-], [n_points x n_components]. May be null.
    */
    const double* K_guess;
};

/*!
    Outputs of a batched PT flash, allocated by ALFAsim. Per-phase arrays have
    `COMPOSITIONAL_FLASH_MAX_PHASES` slots per point; slots past `n_phases` are ignored.

    ALFAsim validates every result before using it, within a tolerance of 1e-6: labels must be
    unique and valid, every phase listed must have a positive F, F must sum to 1, each phase
    composition must sum to 1, and the phases must add up to the global composition
    (sum of F * x equal to z for every component). An invalid result fails the flash.
*/
struct CompositionalFlashOutput
{
    int struct_version;
    int struct_size;
    int* n_phases; /*!< Number of phases found, [n_points].*/
    /*!
        `CompositionalFlashPhaseLabel` of each slot,
        [n_points x COMPOSITIONAL_FLASH_MAX_PHASES].
    */
    int* phase_label;
    double* F; /*!< Molar phase fractions [-], [n_points x COMPOSITIONAL_FLASH_MAX_PHASES].*/
    /*!
        Phase molar compositions [-],
        [n_points x COMPOSITIONAL_FLASH_MAX_PHASES x n_components].
    */
    double* x;
    int* status; /*!< OK (0) for each converged point, anything else for a failure.*/
    /*!
        Optional compressibility factor of each phase [-],
        [n_points x COMPOSITIONAL_FLASH_MAX_PHASES]. ALFAsim recomputes Z from `x` with its
        own equation of state unless the plugin fills it and sets `provided_Z` to non-zero.
    */
    double* Z;
    int provided_Z;
};

#endif
