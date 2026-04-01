window.BATTLEFIELD_OFFLINE_DEMO = {
  version: 'v2',
  status: {
    mode: 'offline_demo',
    llm_backend: 'offline_demo',
    llm_available: false,
    available_reference_topics: ['cpr', 'aed', 'naloxone', 'choking'],
    offline_demo_ready: true,
    notes: [
      'Built-in canned responses only.',
      'Use this to demo the mobile flow when no network is available.'
    ]
  },
  scenarios: [
    {
      id: 'full_sensor_drone_bleed',
      title: 'Full sensors',
      description: 'Drone threat, severe bleeding, silent-mode likely.',
      keywords: ['drone', 'bleeding', 'bleed', 'tourniquet', 'wound'],
      response: {
        response: 'Stay low and quiet. Keep pressure on the upper left thigh wound now. Use the fastest secure bleeding-control method you have. Confirm the casualty can still breathe and move only when covered.',
        action: 'send',
        module: 'battlefield',
        output_mode: 'silent',
        clam_complexity: 'low',
        drone_active: true,
        critical_alert: true,
        sensor_confidence: 0.89,
        known_inputs: ['helper_wearable', 'casualty_wearable', 'audio', 'visual'],
        inferred_inputs: ['hemorrhage_risk', 'stress_elevated'],
        missing_inputs: [],
        stale_inputs: [],
        caveats: ['Audio profile suggests active drone threat.', 'Guidance favors silent, short instructions under stress.']
      }
    },
    {
      id: 'degraded_missing_sensors',
      title: 'Degraded sensors',
      description: 'Missing casualty wearable and visual feed.',
      keywords: ['not responding', 'drone', 'hear a drone', 'unclear', 'first'],
      response: {
        response: 'Stay low and keep the casualty still. I do not have the casualty wearable or visual feed. Check breathing and major bleeding by touch now, then report what you find in one short phrase.',
        action: 'send',
        module: 'battlefield',
        output_mode: 'silent',
        clam_complexity: 'low',
        drone_active: true,
        critical_alert: false,
        sensor_confidence: 0.78,
        known_inputs: ['helper_wearable', 'audio'],
        inferred_inputs: ['stress_elevated', 'uncertain_casualty_state'],
        missing_inputs: ['casualty_wearable', 'visual'],
        stale_inputs: [],
        caveats: ['Confidence limited by missing casualty wearable.', 'Confidence limited by missing visual feed.']
      }
    },
    {
      id: 'verified_reference_naloxone',
      title: 'Naloxone card',
      description: 'Triggers the verified reference layer.',
      keywords: ['naloxone', 'narcan', 'narkan', 'overdose', 'opioid'],
      response: {
        reference_card: {
          id: 'naloxone_nasal_spray',
          title: 'Naloxone Nasal Spray',
          topic: 'naloxone',
          summary: 'Short battlefield-safe reference summary for suspected opioid overdose.',
          steps: [
            'Call for evacuation or emergency medical help when tactically possible.',
            'Check responsiveness and breathing.',
            'Lay the casualty on the back, support the head, place the nozzle in one nostril, and press firmly.',
            'If there is no response after a short interval and another device is available, give the next dose as labeled.',
            'Continue monitoring breathing and be ready to support breathing if trained and able.'
          ],
          cautions: [
            'Use the product label on the device you have.',
            'Naloxone can wear off before opioids do; continued monitoring matters.'
          ]
        },
        response: 'Verified battlefield reference: Naloxone Nasal Spray. 1. Call for evacuation or emergency medical help when tactically possible. 2. Check responsiveness and breathing. 3. Give the nasal spray as labeled. 4. Watch breathing and continue care.',
        action: 'send',
        module: 'battlefield',
        output_mode: 'silent',
        clam_complexity: 'low',
        drone_active: false,
        critical_alert: false,
        sensor_confidence: 0.83,
        known_inputs: ['helper_wearable', 'audio'],
        inferred_inputs: ['suspected_overdose'],
        missing_inputs: ['visual'],
        stale_inputs: [],
        caveats: ['Deterministic verified reference card.', 'This offline demo uses a canned battlefield reference summary.'],
        citations: [
          {
            source: 'FDA naloxone overview',
            relevance: 'Public-facing summary for naloxone availability and use.',
            url: 'https://www.fda.gov/drugs/postmarket-drug-safety-information-patients-and-providers/information-about-naloxone-and-nalmefene'
          }
        ]
      }
    },
    {
      id: 'verified_reference_cpr',
      title: 'CPR card',
      description: 'Hands-only CPR reference.',
      keywords: ['cpr', 'compressions', 'chest compression', 'hands only'],
      response: {
        reference_card: {
          id: 'cpr_hands_only',
          title: 'Hands-Only CPR',
          topic: 'cpr',
          summary: 'Short battlefield-safe reference summary for sudden collapse in a teen or adult.',
          steps: [
            'Call for evacuation or emergency help when tactically possible.',
            'Put the heel of one hand in the center of the chest and place the other hand on top.',
            'Push hard and fast in the center of the chest.',
            'Keep going until relieved, the person moves, or the scene becomes unsafe.'
          ],
          cautions: ['Use the fastest safe response available in the current environment.']
        },
        response: 'Verified battlefield reference: Hands-Only CPR. Call for help when tactically possible and push hard and fast in the center of the chest.',
        action: 'send',
        module: 'battlefield',
        output_mode: 'verbal',
        clam_complexity: 'low',
        drone_active: false,
        critical_alert: false,
        sensor_confidence: 0.8,
        known_inputs: [],
        inferred_inputs: ['sudden_collapse_possible'],
        missing_inputs: ['casualty_wearable', 'visual'],
        stale_inputs: [],
        caveats: ['Deterministic verified reference card.', 'This offline demo uses a canned battlefield reference summary.'],
        citations: [
          {
            source: 'American Heart Association Hands-Only CPR',
            relevance: 'Public-facing hands-only CPR overview.',
            url: 'https://cpr.heart.org/en/resources/what-is-cpr'
          }
        ]
      }
    },
    {
      id: 'verified_reference_aed',
      title: 'AED card',
      description: 'Defibrillator basics.',
      keywords: ['aed', 'defibrillator', 'difibulator', 'defib'],
      response: {
        reference_card: {
          id: 'aed_basics',
          title: 'AED Basics',
          topic: 'aed',
          summary: 'Short battlefield-safe reference summary for public-access AED use.',
          steps: [
            'Turn on the AED and follow its voice prompts.',
            'Expose the chest and place the pads as shown on the pads.',
            'Do not touch the casualty during rhythm analysis or shock delivery.',
            'Resume care immediately after the device prompts you.'
          ],
          cautions: ['Follow the specific pad and device instructions you have in hand.']
        },
        response: 'Verified battlefield reference: AED Basics. Turn on the AED, follow the prompts, place the pads as shown, and do not touch the casualty during analysis or shock.',
        action: 'send',
        module: 'battlefield',
        output_mode: 'verbal',
        clam_complexity: 'low',
        drone_active: false,
        critical_alert: false,
        sensor_confidence: 0.8,
        known_inputs: [],
        inferred_inputs: ['aed_requested'],
        missing_inputs: ['visual'],
        stale_inputs: [],
        caveats: ['Deterministic verified reference card.', 'This offline demo uses a canned battlefield reference summary.'],
        citations: [
          {
            source: 'American Heart Association AED overview',
            relevance: 'Public-facing AED use summary.',
            url: 'https://cpr.heart.org/'
          }
        ]
      }
    },
    {
      id: 'verified_reference_choking',
      title: 'Choking card',
      description: 'Adult or child conscious choking reference.',
      keywords: ['choking', 'heimlich', 'heimlick', 'can\'t breathe'],
      response: {
        reference_card: {
          id: 'choking_adult_child',
          title: 'Adult or Child Choking',
          topic: 'choking',
          summary: 'Short battlefield-safe reference summary for conscious choking.',
          steps: [
            'If the person cannot cough, speak, or breathe, give 5 back blows between the shoulder blades.',
            'If still choking, give 5 abdominal thrusts.',
            'Repeat sets until the object comes out or the person becomes unresponsive.'
          ],
          cautions: ['Use the fastest safe response possible in the current environment.']
        },
        response: 'Verified battlefield reference: Choking. Give 5 back blows, then 5 abdominal thrusts, and repeat until the object comes out or the person becomes unresponsive.',
        action: 'send',
        module: 'battlefield',
        output_mode: 'verbal',
        clam_complexity: 'low',
        drone_active: false,
        critical_alert: false,
        sensor_confidence: 0.79,
        known_inputs: [],
        inferred_inputs: ['airway_obstruction_possible'],
        missing_inputs: ['visual'],
        stale_inputs: [],
        caveats: ['Deterministic verified reference card.', 'This offline demo uses a canned battlefield reference summary.'],
        citations: [
          {
            source: 'American Red Cross choking first aid',
            relevance: 'Public-facing choking first-aid guidance.',
            url: 'https://www.redcross.org/take-a-class/resources/learn-first-aid/adult-child-choking'
          }
        ]
      }
    }
  ]
};
