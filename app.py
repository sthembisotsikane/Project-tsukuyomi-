
# --------------------------------------------------
# CINEMATIC TSUKUYOMI HEADER
# --------------------------------------------------

st.markdown("""
<style>

.tsukuyomi-header {
    text-align: center;
    padding: 22px 5px 25px;
}

.moon {
    font-size: 48px;
    display: inline-block;
    animation: moonPulse 3s ease-in-out infinite;
    filter: drop-shadow(0 0 10px #aaa);
}

.tsukuyomi-title {
    font-size: clamp(25px, 5vw, 48px);
    font-weight: 900;
    letter-spacing: 3px;
    background: linear-gradient(
        110deg,
        #777777,
        #ffffff,
        #aaaaaa,
        #ffffff,
        #777777
    );
    background-size: 250% auto;
    color: transparent;
    background-clip: text;
    -webkit-background-clip: text;
    animation: silverShimmer 5s linear infinite;
    margin: 8px 0;
}

.eye {
    display: inline-block;
    width: 0.85em;
    height: 0.85em;
    vertical-align: -0.12em;
    animation: eyeGlow 3s ease-in-out infinite;
}

.eye svg {
    width: 100%;
    height: 100%;
    overflow: visible;
}

.iris {
    transform-origin: center;
    animation: eyeRotate 12s linear infinite;
}

.subtitle {
    color: #999999;
    font-size: 11px;
    letter-spacing: 4px;
    margin-top: 12px;
}

@keyframes moonPulse {
    0%, 100% {
        filter: drop-shadow(0 0 5px #888);
        transform: scale(1);
    }
    50% {
        filter: drop-shadow(0 0 20px #fff);
        transform: scale(1.08);
    }
}

@keyframes silverShimmer {
    to {
        background-position: 250% center;
    }
}

@keyframes eyeGlow {
    0%, 100% {
        filter: drop-shadow(0 0 3px #750000);
    }
    50% {
        filter: drop-shadow(0 0 12px #ff0000);
    }
}

@keyframes eyeRotate {
    to {
        transform: rotate(360deg);
    }
}

</style>

<div class="tsukuyomi-header">

    <div class="moon">🌙</div>

    <div class="tsukuyomi-title">

        PR<span class="eye">
            <svg viewBox="0 0 100 100">
                <circle cx="50" cy="50" r="46" fill="#160000"/>
                <circle cx="50" cy="50" r="39" fill="#a90000"/>
                <g class="iris" fill="#080000">
                    <circle cx="50" cy="50" r="9"/>
                    <path d="M50 12 C69 17 76 34 62 43
                             C56 47 51 40 55 34
                             C61 25 55 18 50 12Z"/>
                    <path d="M88 70 C72 86 53 83 52 67
                             C52 59 61 57 65 64
                             C70 74 81 73 88 70Z"/>
                    <path d="M12 70 C17 49 32 39 43 51
                             C49 57 43 65 36 63
                             C25 59 19 67 12 70Z"/>
                </g>
            </svg>
        </span>JECT

        TSUKUY<span class="eye">
            <svg viewBox="0 0 100 100">
                <circle cx="50" cy="50" r="46" fill="#160000"/>
                <circle cx="50" cy="50" r="39" fill="#a90000"/>
                <g class="iris" fill="#080000">
                    <circle cx="50" cy="50" r="9"/>
                    <path d="M50 12 C69 17 76 34 62 43
                             C56 47 51 40 55 34
                             C61 25 55 18 50 12Z"/>
                    <path d="M88 70 C72 86 53 83 52 67
                             C52 59 61 57 65 64
                             C70 74 81 73 88 70Z"/>
                    <path d="M12 70 C17 49 32 39 43 51
                             C49 57 43 65 36 63
                             C25 59 19 67 12 70Z"/>
                </g>
            </svg>
        </span>MI

    </div>

    <div class="subtitle">
        FOOTBALL INTELLIGENCE · PREDICTIVE ANALYTICS
    </div>

</div>
""", unsafe_allow_html=True)
