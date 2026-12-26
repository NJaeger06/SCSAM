"""Exercise flight transitions through the shipped SDK and mixer."""
def check_flight(processor, frame):
    audio = processor.audio
    ship = frame.vehicle.state
    ship.class_name = "FlightTest"
    settings = ship.flight.settings
    boost = ship.flight.instruments.boost
    coupled, limiter = settings.ifcs_coupled, settings.ifcs_speed_limiter
    coupled.enabled = limiter.enabled = True
    coupled.active = True

    coupling = audio.mode_channels["COUPLING"]
    speed = audio.mode_channels["LIMITER"]

    def step(expected=None, level=None, locked=False, finish=True, modes=(None, None)):
        if finish:
            audio.voice.stop()
            coupling.stop()
            speed.stop()
        if level is not None:
            boost.reserves = level
            boost.critical = locked
        processor.process(type(frame).FromString(frame.SerializeToString()))
        for channel, clip in zip((coupling, speed), modes):
            assert channel.get_sound() is (audio.v[clip] if clip else None), (clip, channel.get_sound())
        actual = audio.voice.get_sound()
        assert actual is (audio.v[expected] if expected else None), (expected, processor.callout)

    step(level=.95)
    coupled.active = False
    step(modes=('DECOUPLED', None))
    step()
    coupled.active = True
    step(modes=('COUPLED', None))
    limiter.active = True
    step(modes=(None, 'LIMITER_ON'))
    limiter.active = False
    step(finish=False, modes=(None, 'LIMITER_OFF'))
    coupled.enabled = False
    coupled.active = False
    step()
    coupled.enabled = True
    step()
    step("BOOST_50", .50)
    step(level=.49)
    step(level=.51)
    step(level=.5)
    step(level=.55)
    step("BOOST_50", .50)
    step("BOOST_LOW", .25, finish=False)
    step("BOOST_CRIT", .10, finish=False)
    step("BOOST_OFF", 0, True, finish=False)
    step(level=.03, locked=True)
    step("BOOST_ON", .12)
    step(level=.90)
    step("BOOST_OFF", .05, True)
    step("BOOST_ON", .60)
    step("BOOST_CRIT", .07)
    step(level=.99)
    ship.flight.instruments.ClearField("boost")
    step()
    boost = ship.flight.instruments.boost
    step(level=.06)
    step(level=.90)
    step(level=0)
    step(level=.20)
    step(level=float("nan"))
    step(level=.08)
    step(level=.95)
    processor.last_frame -= 2
    coupled.active = True
    step(level=.14)
    processor.warnings["COUPLING"] = False
    coupled.active = False
    step()
    processor.warnings["COUPLING"] = True
    step()
    step(level=.95)
    ship.annunciators.misl = 5
    step("MISSILE", .45)
    assert processor.flight_calls.pending_boost
    # A sustained missile warning must not block either change or a quick reversal.
    coupled.active = limiter.active = True
    step("MISSILE", finish=False, modes=("COUPLED", "LIMITER_ON"))
    assert audio.tone.get_sound() is audio.b["MISSILE"]
    limiter.active = False
    step("MISSILE", finish=False, modes=("COUPLED", "LIMITER_OFF"))
    assert processor.flight_calls.pending_boost
    processor.acknowledge()
    assert not coupling.get_busy() and not speed.get_busy()
    ship.annunciators.misl = 1
    step()
    step(level=.95)
    ship.annunciators.misl = 5
    step("MISSILE", .20)
    step(level=.8)
    assert not processor.flight_calls.pending_boost
    ship.annunciators.misl = 1
    step()
    processor.reset()

    # Simultaneous transitions, terrain and radar, followed by a new hazard.
    ship.annunciators.misl = 6
    inst = ship.flight.instruments
    inst.radar_altitude = 60
    inst.vertical_speed_indicator = -20
    step("TERRAIN")
    coupled.active, limiter.active = False, True
    step("TERRAIN", finish=False, modes=("DECOUPLED", "LIMITER_ON"))
    assert audio.radar.get_sound() is audio.b["LOCK"]
    ship.annunciators.misl = 5
    step("MISSILE", finish=False, modes=("DECOUPLED", "LIMITER_ON"))
    assert not audio.radar.get_busy()

    from settings import load_settings
    prefs, _ = load_settings()
    prefs["warnings"]["LIMITER"] = False
    processor.apply_settings(prefs)
    assert not speed.get_busy() and coupling.get_busy() and audio.tone.get_busy()
    limiter.active = False
    step("MISSILE", finish=False, modes=("DECOUPLED", None))
    prefs["warnings"]["LIMITER"] = True
    processor.apply_settings(prefs)
    step("MISSILE", finish=False, modes=("DECOUPLED", None))
    processor.reset()
    assert not coupling.get_busy() and not speed.get_busy()
