// ===== PINTEREST v3 (29/12/2026) - in coda allo snippet WPCode 22600. Per spegnerlo: togliere da qui in giu'.
// Sorgente: agenti-gemini/rubriche/pinterest_alloradillo/snippet_pinterest_v3.php
// Le schede le CONSEGNA ogni notte il programma pin.yml (alloradillo-motori): Altervista non lascia leggere GitHub dal sito.
// 1) in testa a ogni feed le schede consegnate; 2) grafica nuova e testi migliori
// per gli articoli dal 30/12; 3) gli articoli gia' usciti restano identici, cosi' Pinterest non li ripubblica.
if ( ! function_exists( 'apin3_schede' ) ) {
define( 'APIN3_DAL', '2026-12-30 00:00:00' );

function apin3_schede( $sezione ) {
    $d = get_option( 'apin3_schede', array() );
    $out = array();
    foreach ( is_array( $d ) ? $d : array() as $p ) {
        if ( ( $p['sezione'] ?? '' ) !== $sezione || ( $p['dal'] ?? '9999' ) > current_time( 'Y-m-d' ) ) { continue; }
        if ( 0 !== strpos( $p['link'] ?? '', home_url( '/' ) ) || ! preg_match( '/^[a-z0-9-]{1,40}$/', $p['id'] ?? '' ) ) { continue; }
        $out[] = $p;
    }
    return array_slice( $out, 0, 25 );
}

function apin3_foto_scheda( $id ) {
    $d = apin_cartella();
    return file_exists( $d['dir'] . '/pin-' . $id . '.jpg' ) ? $d['url'] . '/pin-' . $id . '.jpg' : '';
}

// Consegna: POST /wp-json/alloradillo/v1/pin con {pin:[...]}, oppure ?id=NOME con il file jpg come corpo. Solo redazione.
add_action( 'rest_api_init', function () {
    register_rest_route( 'alloradillo/v1', '/pin', array(
        'methods' => array( 'GET', 'POST' ),
        'permission_callback' => function () { return current_user_can( 'edit_others_posts' ); },
        'callback' => function ( $q ) {
            $d = apin_cartella();
            $id = (string) $q->get_param( 'id' );
            $c = '' === $id ? (array) $q->get_json_params() : array();
            if ( '' !== $id && 'POST' === $q->get_method() ) {
                $b = $q->get_body();
                $m = $b ? @getimagesizefromstring( $b ) : false;
                if ( ! preg_match( '/^[a-z0-9-]{1,40}$/', $id ) || ! $m || 1000 !== $m[0] || 1500 !== $m[1] || 'image/jpeg' !== $m['mime'] ) {
                    return new WP_Error( 'pin_immagine', 'Immagine non valida', array( 'status' => 400 ) );
                }
                file_put_contents( $d['dir'] . '/pin-' . $id . '.jpg', $b );
            } elseif ( isset( $c['pin'] ) && is_array( $c['pin'] ) ) {
                $lista = array();
                foreach ( array_slice( $c['pin'], 0, 600 ) as $p ) {
                    $r = array();
                    foreach ( array( 'id', 'sezione', 'dal', 'link', 'titolo', 'descrizione' ) as $k ) { $r[ $k ] = wp_strip_all_tags( (string) ( $p[ $k ] ?? '' ) ); }
                    $lista[] = $r;
                }
                update_option( 'apin3_schede', $lista, false );
            }
            $foto = array();
            foreach ( (array) glob( $d['dir'] . '/pin-*.jpg' ) as $f ) { $foto[ substr( basename( $f, '.jpg' ), 4 ) ] = md5_file( $f ); }
            return array( 'schede' => count( (array) get_option( 'apin3_schede', array() ) ), 'foto' => (object) $foto );
        },
    ) );
} );

// Titolo grande in alto su colore pieno, foto intera sotto (mai tagliata se orizzontale).
function apin3_disegna( $dati, $titolo, $etichetta, $sezione, $font ) {
    $src = $dati ? @imagecreatefromstring( $dati ) : false;
    if ( ! $src ) { return false; }
    $tinte = array( 'poesie' => 0, 'libri' => 1, 'arte' => 2, 'canzoni' => 3, 'cinema' => 0, 'curiosita' => 3, 'parole' => 2, 'itinerari' => 1, 'eccoperche' => 2 );
    $set = array(
        array( array( 36, 57, 44 ), array( 251, 247, 238 ), array( 191, 224, 198 ) ),
        array( array( 244, 236, 220 ), array( 36, 57, 44 ), array( 179, 36, 15 ) ),
        array( array( 191, 224, 198 ), array( 29, 48, 36 ), array( 142, 28, 11 ) ),
        array( array( 142, 28, 11 ), array( 251, 241, 228 ), array( 243, 201, 168 ) ),
    );
    $c = $set[ $tinte[ $sezione ] ?? 0 ];
    $im = imagecreatetruecolor( 1000, 1500 );
    $bg = imagecolorallocate( $im, ...$c[0] );
    $fg = imagecolorallocate( $im, ...$c[1] );
    $ac = imagecolorallocate( $im, ...$c[2] );
    imagefilledrectangle( $im, 0, 0, 1000, 1500, $bg );
    $sw = imagesx( $src );
    $sh = imagesy( $src );
    $ph = $sw / $sh >= 1.3 ? (int) round( 1000 * $sh / $sw ) : 750;
    $scala = max( 1000 / $sw, $ph / $sh );
    $cw = 1000 / $scala;
    $ch = $ph / $scala;
    $py = 1500 - 130 - $ph;
    imagecopyresampled( $im, $src, 0, $py, (int) ( ( $sw - $cw ) / 2 ), (int) ( ( $sh - $ch ) * 0.3 ), 1000, $ph, (int) $cw, (int) $ch );
    imagedestroy( $src );
    apin_scrivi_spaziato( $im, 24, 70, 112, $ac, $font, $etichetta, 4 );
    $titolo = trim( preg_replace( '/\s+/u', ' ', $titolo ) );
    $size = 84;
    do {
        $righe = apin_righe( $titolo, $font, $size, 860 );
        $largo = 0;
        foreach ( $righe as $r ) { $b = imagettfbbox( $size, 0, $font, $r ); $largo = max( $largo, $b[2] - $b[0] ); }
        $entra = $largo <= 862 && count( $righe ) * $size * 1.32 <= $py - 190;
        $size -= 3;
    } while ( ! $entra && $size >= 36 );
    $size += 3;
    if ( ! $entra ) { imagedestroy( $im ); return false; }
    $y = 150 + $size * 1.2;
    foreach ( $righe as $r ) {
        foreach ( array( 0, 1, 2 ) as $k ) { imagettftext( $im, $size, 0, 70 + $k, (int) $y, $fg, $font, $r ); }
        $y += $size * 1.32;
    }
    imagettftext( $im, 28, 0, 70, 1448, $fg, $font, 'alloradillo.com' );
    return $im;
}

function apin3_foto_articolo( $p, $sezione, $img, &$budget ) {
    $d = apin_cartella();
    $f = '/' . $p->ID . '-' . $sezione . '-v3.jpg';
    if ( ! file_exists( $d['dir'] . $f ) ) {
        if ( $budget-- <= 0 || ! apin_font() ) { return ''; }
        $t = html_entity_decode( wp_strip_all_tags( get_the_title( $p ) ), ENT_QUOTES | ENT_HTML5, 'UTF-8' );
        $im = apin3_disegna( apin_dati_foto( $img ), $t, apin_etichetta( $sezione ), $sezione, apin_font() );
        if ( ! $im ) { return ''; }
        imagejpeg( $im, $d['dir'] . $f, 88 );
        imagedestroy( $im );
    }
    return $d['url'] . $f;
}

function apin3_voce( $titolo, $link, $guid, $data, $desc, $img ) {
    $titolo = html_entity_decode( wp_strip_all_tags( $titolo ), ENT_QUOTES | ENT_HTML5, 'UTF-8' );
    if ( mb_strlen( $titolo ) > 100 ) { $titolo = rtrim( mb_substr( $titolo, 0, 97 ), ' ,.;:-' ) . '...'; }
    return '<item><title>' . apin_x( $titolo ) . '</title><link>' . apin_x( $link ) . '</link><guid isPermaLink="false">' . apin_x( $guid ) . '</guid><pubDate>' . $data
        . '</pubDate><description>' . apin_x( mb_substr( $desc, 0, 480 ) ) . '</description><media:content url="' . esc_url( $img ) . '" medium="image"/></item>';
}

function apin3_feed() {
    $s = isset( $_GET['sezione'] ) ? sanitize_key( wp_unslash( $_GET['sezione'] ) ) : '';
    $budget = 6;
    $utm = '?utm_source=pinterest&utm_medium=social&utm_campaign=';
    $dal = get_gmt_from_date( APIN3_DAL );
    header( 'Content-Type: application/rss+xml; charset=UTF-8' );
    echo '<?xml version="1.0" encoding="UTF-8"?>' . "\n" . '<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel><title>Alloradillo - ' . apin_x( $s ) . '</title><link>' . esc_url( home_url( '/' ) ) . '</link><description>Alloradillo</description>';
    foreach ( apin3_schede( $s ) as $c ) {
        $img = apin3_foto_scheda( $c['id'] );
        if ( ! $img ) { continue; }
        echo apin3_voce( $c['titolo'], $c['link'] . $utm . 'scheda-' . $c['id'], 'scheda-' . $c['id'], gmdate( 'D, d M Y 08:00:00 +0000', strtotime( $c['dal'] ) ), $c['descrizione'], $img );
    }
    foreach ( apin_articoli( $s ) as $it ) {
        $p = $it['post'];
        $desc = wp_strip_all_tags( $p->post_excerpt ? $p->post_excerpt : wp_trim_words( strip_shortcodes( $p->post_content ), 40, '...' ) );
        if ( $p->post_date_gmt >= $dal ) {
            // la parola del giorno e' un gioco che dura un giorno; le parole «significato e origine» hanno gia' la loro scheda
            if ( has_category( 35687, $p ) || false !== mb_stripos( $p->post_title, 'significato e origine' ) ) { continue; }
            if ( 0 !== strpos( $it['img'], home_url( '/' ) ) ) { continue; } // mai copertine prese da altri siti
            $img = apin3_foto_articolo( $p, $s, $it['img'], $budget );
            if ( ! $img ) { continue; }
            echo apin3_voce( get_the_title( $p ), get_permalink( $p ) . $utm . $p->ID, get_permalink( $p ), mysql2date( 'D, d M Y H:i:s +0000', $p->post_date_gmt, false ), $desc, $img );
            continue;
        }
        $img = $it['img'];
        if ( apin_vuole_verticale( $p, $s ) ) {
            $v = apin_verticale( $p, $s, $it['img'], $budget );
            if ( '' === $v ) { continue; }
            if ( $v ) { $img = $v; }
        }
        echo '<item><title>' . apin_x( wp_strip_all_tags( get_the_title( $p ) ) ) . '</title><link>' . esc_url( get_permalink( $p ) ) . '</link><guid isPermaLink="true">' . esc_url( get_permalink( $p ) ) . '</guid><pubDate>' . esc_html( mysql2date( 'D, d M Y H:i:s +0000', $p->post_date_gmt, false ) ) . '</pubDate><description>'
            . apin_x( 'canzoni' === $s ? 'Testo, video e storia della canzone su Alloradillo.' : $desc ) . '</description><media:content url="' . esc_url( $img ) . '" medium="image"/></item>';
    }
    echo '</channel></rss>';
    exit;
}
add_action( 'do_feed_apin', 'apin3_feed', 1 );
// Controllo, solo amministratore: /wp-admin/?apin=schede
add_action( 'admin_init', function () {
    if ( ! isset( $_GET['apin'] ) || 'schede' !== $_GET['apin'] || ! current_user_can( 'manage_options' ) ) { return; }
    $h = 'Schede consegnate: ' . count( (array) get_option( 'apin3_schede', array() ) );
    foreach ( array_keys( apin_sezioni() ) as $s ) {
        $h .= '<br>' . esc_html( $s ) . ': ';
        foreach ( apin3_schede( $s ) as $c ) { $h .= esc_html( $c['id'] . ' ' . $c['dal'] . ( apin3_foto_scheda( $c['id'] ) ? ' foto ok' : ' FOTO MANCANTE' ) ) . '; '; }
    }
    wp_die( $h, 'Pinterest schede', array( 'response' => 200 ) );
} );
}
