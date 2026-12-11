import bpy, numpy as np, os, sys
src, out = sys.argv[sys.argv.index('--')+1:sys.argv.index('--')+3]
os.makedirs(out, exist_ok=True)
for f, nom in [('IMG_20261123_195452.jpg','frente'),('IMG_20261123_195503.jpg','perfil_derecho'),('IMG_20261123_195510.jpg','perfil_izquierdo'),('IMG_20261123_195519.jpg','espalda')]:
    im = bpy.data.images.load(os.path.join(src, f)); w, h = im.size
    a = np.empty(w*h*4, np.float32); im.pixels.foreach_get(a); a = a.reshape(h, w, 4)
    a = a[:h//4*4, :w//4*4].reshape(h//4, 4, w//4, 4, 4).mean(axis=(1, 3))
    o = bpy.data.images.new(nom, w//4, h//4); o.pixels.foreach_set(a.ravel())
    o.filepath_raw = os.path.join(out, nom + '.png'); o.file_format = 'PNG'; o.save()
