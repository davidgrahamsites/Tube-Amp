window.MATR0206_READINGS={
 "bench": {
  "date": "December 26, 2026",
  "sample": "Mable MATR0206 · B+, P1, P2",
  "meter": "DT9205A · 200 Ω · pointed tips on upper contacts",
  "p1_ohm": [
   164.1,
   164.2
  ],
  "p2_ohm": 166.9,
  "series_ohm": 331.0,
  "probes_ohm": 0.3,
  "low_ohm": 0.9,
  "first_ohm": [
   0.6,
   0.7
  ],
  "second_ohm": 0.6,
  "resistors_kohm": [
   99.5,
   99.4
  ],
  "parallel_kohm": 49.7,
  "capacitor_mark": [
   "KNSHCA",
   "272J2000V",
   "MMKP2"
  ],
  "capacitance_nf": 2.57,
  "capacitor_trials": [
   {
    "label": "C1",
    "raw_nF": [
     2.57,
     2.57
    ],
    "if_additive_nF": [
     2.56,
     2.56
    ],
    "limits_nF": [
     2.47575,
     2.66425
    ],
    "events": [
     420,
     422
    ]
   },
   {
    "label": "C2",
    "raw_nF": [
     2.57
    ],
    "if_additive_nF": [
     2.56
    ],
    "limits_nF": [
     2.47575,
     2.66425
    ],
    "events": [
     423
    ]
   },
   {
    "label": "C3",
    "raw_nF": [
     2.57,
     2.58
    ],
    "if_additive_nF": [
     2.56,
     2.57
    ],
    "limits_nF": [
     2.47575,
     2.6745
    ],
    "events": [
     424
    ]
   },
   {
    "label": "C4",
    "raw_nF": [
     2.59
    ],
    "if_additive_nF": [
     2.58
    ],
    "limits_nF": [
     2.49525,
     2.68475
    ],
    "events": [
     425
    ]
   },
   {
    "label": "C5",
    "raw_nF": [
     2.59
    ],
    "if_additive_nF": [
     2.58
    ],
    "limits_nF": [
     2.49525,
     2.68475
    ],
    "events": [
     425
    ]
   }
  ],
  "empty_socket_nf": 0.01,
  "chosen_capacitor": null
 },
 "meter_trial": {
  "meter_note": "Conditional on matching model, ranges, accuracy period and environment. No contact spread added.",
  "conditions": "First year, 23 ±5 °C and below 75% RH. Counts from the reported decimal places.",
  "spec": "https://www.mantech.co.za/datasheets/products/DT9205A-190514A.pdf#page=2",
  "p1_ohm": [
   162.4872,
   165.8136
  ],
  "p2_ohm": [
   165.2648,
   168.5352
  ],
  "overlap_ohm": 0.5488,
  "independent_difference_ohm": [
   -0.0096,
   1.2096
  ],
  "physical_difference_ohm": [
   0.0,
   1.2096
  ],
  "individual_kohm": [
   [
    98.604,
    100.396
   ],
   [
    98.5048,
    100.2952
   ]
  ],
  "predicted_parallel_kohm": [
   49.277187518771356,
   50.17278734294279
  ],
  "parallel_kohm": [
   49.2024,
   50.1976
  ],
  "cap_nF": [
   2.47575,
   2.66425
  ],
  "marked_span_nF": [
   2.565,
   2.835
  ],
  "lower_headroom_pF": 5.0,
  "cmargin_nF": 0.09425,
  "delta_percent": -4.814814814814815,
  "matched_meter": false,
  "calibrated": false,
  "reader": "0bc3fa5798e60f4b6802125fd64f134e2fcaf35fd017c6b9e9a61f90004c685a",
  "approved": false,
  "actual_error": null
 },
 "calculation": {
  "full_ohm": [
   331.0,
   331.1
  ],
  "gap_ohm": 2.7,
  "equal_limit_ohm": 1.35,
  "low_ohm": 0.6,
  "predicted_kohm": 49.72498743086979,
  "percent_from_50": -0.5500251382604238,
  "parallel_diff_ohm": -24.9874308697855,
  "limit_kohm": 0.2
 },
 "events": {
  "398": ".331",
  "402": "on 200 it's 00.3",
  "403": "it's absoltely the metal of the contact that was tested",
  "405": "P1 reads 00.6",
  "406": "If I go on the lower part where they're solder it displays one if I go on the upper part with the flat tab, then it reads zero0.4",
  "407": "it fluctuates between 164.1 and 164.2",
  "408": "166.9",
  "410": "00.9",
  "411": "fluctuating between 00.6 and 00.7 with it usually closer to 00.6",
  "413": "sorry, that was a wrong reading. I did the wrong test. let me do the one you just described . it reads 1",
  "414": "00.6",
  "415": "by the way, I'm doing tests for the effects loop as we go",
  "416": "99.5",
  "417": "99.4",
  "418": "49.7",
  "419": "KNSHCA\n272J2000V\nMMKP2",
  "420": "2.57",
  "421": "0.01",
  "422": "2.57 (the same one)",
  "423": "2.57",
  "424": "flash from 2.58 to 2.57 - mostly 2.58",
  "425": "i read 4 and 5 and they read 2.59"
 },
 "ledger": "../../../brain/feedback/events.json",
 "source_hash": "b6aabe6a7b4bb8952f328e4e30432bb81e31edbdb6cc0379c13ea5220774c04d",
 "selected": null,
 "loaded_gain": null,
 "hardware_approved": false,
 "release": false
};
