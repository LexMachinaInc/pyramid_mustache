import os.path
import re
from unittest import mock

from chevron import render
from chevron.renderer import _get_key, _get_partial
from pyramid.path import AssetResolver
from pyramid.i18n import get_localizer
from pyramid.i18n import TranslationStringFactory
from pyramid.settings import (
    aslist,
)


def is_nonstr_iter(v):
    if isinstance(v, str):
        return False
    return hasattr(v, "__iter__")


def pm_get_key(*args, **kwargs):
    v = _get_key(*args, **kwargs)
    if isinstance(v, list):
        if len(v) == 1 and isinstance(v[0], str):
            return "".join(v)

    return v


def pm_get_partial(name, partials_dict, partials_path, partials_ext):
    if isinstance(partials_path, list):
        for a_partials_path in partials_path:
            if partial := _get_partial(
                name, partials_dict, a_partials_path, partials_ext
            ):
                return partial

    return ""


def includeme(config):
    config.add_renderer(".mustache", MustacheRendererFactory)


_ = TranslationStringFactory("pyramid_mustache")


class MustacheRendererFactory(object):
    def __init__(self, info):
        self.info = info
        self.mustache_directories = self.info.settings.get("mustache.directories")
        if not is_nonstr_iter(self.mustache_directories):
            self.mustache_directories = aslist(
                self.mustache_directories or "",
                flatten=True,
            )

    def route_path(self, data):
        split_data = data.split(" ")
        name = split_data[0]

        kwargs = {}

        if len(split_data) > 1:
            arguments = split_data[1]

            kv_pairs = [x.strip().split("=") for x in arguments.split(",")]

            for key, value in kv_pairs:
                kwargs[key.strip()] = value.strip()

        return self.request.route_path(name, **kwargs)

    def translate(self, text):
        if self.request.localizer:
            localizer = self.request.localizer
        else:
            localizer = get_localizer(self.request)

        if self.request.translate:
            translate = self.request.translate
        else:
            translate = _

        translated = localizer.translate(translate(text))

        return translated

    def lorem_ipsum(self, number):
        lorem = """Lorem ipsum dolor sit amet, consectetur adipiscing elit.
        Fusce nulla felis, semper id aliquam vel, condimentum sed libero.
        Sed volutpat iaculis pellentesque. Cras dui lectus, pretium vel
        fermentum pretium, faucibus non tellus. Morbi semper auctor diam id
        molestie. Maecenas aliquam aliquam ultricies. Nam ut turpis mi,
        scelerisque aliquet odio. Proin in nulla a diam pretium ornare. Donec
        ipsum justo, egestas ac semper non, blandit ac mauris. Nulla ultrices,
        neque non egestas adipiscing, massa velit volutpat tellus, sit amet
        fermentum tellus risus id quam. Vivamus hendrerit fringilla egestas.
        Nunc sit amet arcu id erat interdum dictum vitae quis risus. Sed
        porttitor dui vel elit pharetra ut hendrerit lorem ornare. Mauris id
        augue augue, sit amet facilisis justo.
        """

        data = []
        for i in range(int(number.strip())):
            data.append(lorem)

        return "<br />".join(data)

    def render_template(self, name):
        ar = AssetResolver(self.info.package)
        full_path = ar.resolve(name).abspath()
        template_fh = open(full_path)
        template_stream = template_fh.read()
        template_fh.close()

        mustache_directories = self.mustache_directories or [os.path.dirname(full_path)]

        with mock.patch("chevron.renderer._get_key", new=pm_get_key), mock.patch(
            "chevron.renderer._get_partial", new=pm_get_partial
        ):
            return render(
                template_stream,
                data=self.value,
                partials_path=mustache_directories,
                partials_ext="mustache",
            )

    def __call__(self, value, system):
        self.request = system["req"]
        self.value = value

        value["_"] = self.translate
        value["lorem"] = self.lorem_ipsum
        value["route_path"] = self.route_path

        return self.render_template(self.info.name)


def extract_mustache(fileobj, keywords, comment_tags, options):
    """Extract messages from mustache files.
    :param fileobj: the file-like object the messages should be extracted
                    from
    :param keywords: a list of keywords (i.e. function names) that should
                     be recognized as translation functions
    :param comment_tags: a list of translator tags to search for and
                         include in the results
    :param options: a dictionary of additional options (optional)
    :return: an iterator over ``(lineno, funcname, message, comments)``
             tuples
    :rtype: ``iterator``
    """
    tag_re = r"\{\{\#_\}\}(.+)\{\{\/_\}\}"
    p = re.compile(tag_re, flags=re.DOTALL | re.MULTILINE)

    content = fileobj.read()

    final_matches = []

    for line_no, line in enumerate(content.split("\n")):
        matches = p.findall(line)
        for match in matches:
            final_matches.append((line_no, match))

    for line, text in final_matches:
        yield (line, "_", text, "")
