#!/usr/bin/env bash
# ==============================================================================
# Controller Bash per Servo Cestino Intelligente (Host di Sviluppo)
# ==============================================================================
# Consente di testare e muovere il piatto rotante direttamente da terminale:
# - Modalità interattiva (menu a tasto singolo)
# - Modalità a riga di comando (es. ./servo_control.sh paper)
# ==============================================================================

set -e

# Colori terminale
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m' # No Color

BAUD=115200
PORT="${PORT:-}"

# Parsing argomenti -p <porta>
while [[ "$#" -gt 0 ]]; do
    case "$1" in
        -p|--port)
            PORT="$2"
            shift 2
            ;;
        *)
            break
            ;;
    esac
done

COMMAND_ARG="${1:-}"
EXTRA_ARG="${2:-}"

# Rilevamento automatico porta seriale se non specificata
detect_port() {
    if [ -n "$PORT" ] && [ -e "$PORT" ]; then
        return 0
    fi

    local cand
    cand=$(ls /dev/ttyACM* /dev/ttyUSB* 2>/dev/null | head -n 1 || true)
    if [ -n "$cand" ]; then
        PORT="$cand"
        return 0
    fi

    echo -e "${RED}[-] Errore: Nessun Arduino rilevato su /dev/ttyACM* o /dev/ttyUSB*.${NC}"
    echo -e "${YELLOW}[!] Collega Arduino tramite USB oppure specifica la porta:${NC}"
    echo -e "    PORT=/dev/ttyACM0 $0"
    echo -e "    $0 -p /dev/ttyACM0"
    exit 1
}

# Configurazione porta e mantenimento descrittore file aperto per evitare reset DTR continuo
init_serial() {
    detect_port
    echo -e "${CYAN}[*] Connessione a ${PORT} @ ${BAUD} baud...${NC}"

    # Configura parametri seriali con stty (raw, 8N1, disabilita hupcl per evitare reboot ATmega)
    stty -F "$PORT" "$BAUD" cs8 -cstopb -parenb -echo -echoe -echok -echoctl -echoke -hupcl raw 2>/dev/null || true

    # Mantieni il file descriptor 3 aperto per lettura/scrittura
    exec 3<> "$PORT"

    # Piccolo ritardo per stabilizzazione eventuale reset iniziale
    sleep 1.2
}

cleanup() {
    exec 3>&- 2>/dev/null || true
}
trap cleanup EXIT

# Invia comando e legge la risposta da FD 3
send_cmd() {
    local cmd="$1"
    local timeout="${2:-2}"

    echo -ne "${cmd}\n" >&3

    # Lettura delle righe di risposta con timeout
    local resp=""
    while read -r -t "$timeout" -u 3 line; do
        line=$(echo "$line" | tr -d '\r\n')
        if [ -n "$line" ]; then
            echo -e "  ${GREEN}◀ ${line}${NC}"
            resp="$line"
            # Se la risposta è finale o un'azione è completata, fermati
            if [[ "$line" == "ACTION_DONE:"* ]] || [[ "$line" == "ERR:"* ]] || [[ "$line" == "PONG" ]] || [[ "$line" == "OK:RESET" ]]; then
                break
            fi
        fi
    done
}

print_header() {
    clear 2>/dev/null || true
    echo -e "${BLUE}=================================================================${NC}"
    echo -e "${BOLD}       ♻️  CONTROLLER BASH SERVO - CESTINO INTELLIGENTE${NC}"
    echo -e "${BLUE}=================================================================${NC}"
    echo -e " Dispositivo collegato : ${YELLOW}${PORT}${NC} (${BAUD} baud)"
    echo -e "${BLUE}-----------------------------------------------------------------${NC}"
}

# Esecuzione comando singolo da argomento
run_single_command() {
    local cmd
    cmd=$(echo "$COMMAND_ARG" | tr '[:lower:]' '[:upper:]')

    case "$cmd" in
        PAPER|CARTA)
            echo -e "${BLUE}[*] Invio comando scarico CARTA (40°)...${NC}"
            send_cmd "PAPER" 4
            ;;
        PLASTIC|PLASTICA)
            echo -e "${YELLOW}[*] Invio comando scarico PLASTICA (140°)...${NC}"
            send_cmd "PLASTIC" 4
            ;;
        RESET|CENTER|CENTRA)
            echo -e "${CYAN}[*] Invio comando RESET / CENTRO al riferimento zero...${NC}"
            send_cmd "RESET" 2
            ;;
        ZERO)
            local deg="${EXTRA_ARG:-105}"
            echo -e "${CYAN}[*] Impostazione e salvataggio riferimento ZERO: ${deg}°...${NC}"
            send_cmd "ZERO:${deg}" 2
            ;;
        STATUS|STATO)
            echo -e "${CYAN}[*] Richiesta STATO servo...${NC}"
            send_cmd "STATUS" 2
            ;;
        PING)
            echo -e "${CYAN}[*] Invio PING...${NC}"
            send_cmd "PING" 2
            ;;
        ANGLE|ANGOLO)
            local deg="${EXTRA_ARG:-105}"
            echo -e "${CYAN}[*] Impostazione angolo: ${deg}°...${NC}"
            send_cmd "ANGLE:${deg}" 2
            ;;
        TEST)
            echo -e "${CYAN}[*] Esecuzione ciclo di test completo...${NC}"
            echo -e "1. Scarico CARTA:"
            send_cmd "PAPER" 4
            sleep 0.5
            echo -e "2. Scarico PLASTICA:"
            send_cmd "PLASTIC" 4
            echo -e "[+] Test completato!"
            ;;
        *)
            echo -e "${RED}[-] Comando non riconosciuto: '$COMMAND_ARG'${NC}"
            echo -e "Uso: $0 [paper|plastic|reset|zero <deg>|status|ping|angle <deg>|test]"
            exit 1
            ;;
    esac
}

# Modalità interattiva
interactive_menu() {
    while true; do
        print_header
        echo -e " Scegli un'azione:"
        echo -e "   ${BOLD}[P]${NC} o ${BOLD}[1]${NC}  -> 📄 Scarica CARTA (Zero - 70°)"
        echo -e "   ${BOLD}[L]${NC} o ${BOLD}[2]${NC}  -> 🧴 Scarica PLASTICA (Zero + 70°)"
        echo -e "   ${BOLD}[R]${NC} o ${BOLD}[0]${NC}  -> 🔄 Centra piatto (riferimento zero)"
        echo -e "   ${BOLD}[Z]${NC}        -> ⚖️  Imposta e salva ZERO (Default orizzontale)"
        echo -e "   ${BOLD}[A]${NC}        -> 📐 Imposta angolo manuale"
        echo -e "   ${BOLD}[S]${NC}        -> ℹ️  Verifica stato servo"
        echo -e "   ${BOLD}[T]${NC}        -> 🧪 Esegui test ciclo automatico"
        echo -e "   ${BOLD}[Q]${NC}        -> 🚪 Esci"
        echo -e "${BLUE}-----------------------------------------------------------------${NC}"
        echo -ne " ${CYAN}Seleziona un'opzione > ${NC}"

        read -rsn1 key
        echo ""

        case "$key" in
            p|P|1)
                echo -e "\n${BLUE}▶ Invio comando CARTA...${NC}"
                send_cmd "PAPER" 4
                ;;
            l|L|2)
                echo -e "\n${YELLOW}▶ Invio comando PLASTICA...${NC}"
                send_cmd "PLASTIC" 4
                ;;
            r|R|0)
                echo -e "\n${CYAN}▶ Invio comando RESET (ritorno a zero)...${NC}"
                send_cmd "RESET" 2
                ;;
            z|Z)
                echo -ne "\n${CYAN}Inserisci nuovo angolo di ZERO orizzontale (50 - 130 gradi): ${NC}"
                read -r input_zero
                if [[ "$input_zero" =~ ^[0-9]+$ ]] && [ "$input_zero" -ge 50 ] && [ "$input_zero" -le 130 ]; then
                    echo -e "${CYAN}▶ Invio ZERO:${input_zero}...${NC}"
                    send_cmd "ZERO:${input_zero}" 2
                else
                    echo -e "${RED}Angolo di zero non valido (deve essere tra 50 e 130).${NC}"
                fi
                ;;
            a|A)
                echo -ne "\n${CYAN}Inserisci angolo desiderato (20 - 160 gradi): ${NC}"
                read -r input_angle
                if [[ "$input_angle" =~ ^[0-9]+$ ]] && [ "$input_angle" -ge 20 ] && [ "$input_angle" -le 160 ]; then
                    echo -e "${CYAN}▶ Invio ANGLE:${input_angle}...${NC}"
                    send_cmd "ANGLE:${input_angle}" 2
                else
                    echo -e "${RED}Angolo non valido (deve essere tra 20 e 160).${NC}"
                fi
                ;;
            s|S)
                echo -e "\n${CYAN}▶ Richiesta stato...${NC}"
                send_cmd "STATUS" 2
                ;;
            t|T)
                echo -e "\n${CYAN}▶ Avvio ciclo demo automatico...${NC}"
                echo -e "1/2 Scarico CARTA:"
                send_cmd "PAPER" 4
                sleep 0.8
                echo -e "2/2 Scarico PLASTICA:"
                send_cmd "PLASTIC" 4
                echo -e "${GREEN}[+] Ciclo completato!${NC}"
                ;;
            q|Q|$'\e')
                echo -e "\n${GREEN}Arrivederci!${NC}"
                break
                ;;
            *)
                echo -e "${RED}Tasto non valido.${NC}"
                ;;
        esac

        echo -e "\n${YELLOW}Premi un tasto per continuare...${NC}"
        read -rsn1 -t 5 || true
    done
}

# Entrypoint
init_serial

if [ -n "$COMMAND_ARG" ]; then
    run_single_command
else
    interactive_menu
fi
